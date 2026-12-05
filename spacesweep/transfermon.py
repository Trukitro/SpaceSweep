"""Passive disk telemetry. No file reads/writes, SMART commands or benchmarks on targets.

PERF_AVERAGE_TIMER: delta ticks / frequency / delta operations (Microsoft WMI).
Disk counters include ALL processes; average I/O size is not file size.
"""
import copy
import re
import threading
import time
import uuid
from . import dockdiag, fsutil, usbdisks

PERF = r'''
$ErrorActionPreference='Stop'
$ids=@{}; Get-CimInstance Win32_DiskDrive | ForEach-Object {$ids[[string]$_.Index]=$_.PNPDeviceID}
$out=@(Get-CimInstance Win32_PerfRawData_PerfDisk_PhysicalDisk | Where-Object {$_.Name -ne '_Total'} | ForEach-Object {
 $n=($_.Name -split ' ')[0]
 [pscustomobject]@{name=$_.Name; device=$ids[$n]; stamp=[string]$_.Timestamp_PerfTime; freq=[string]$_.Frequency_PerfTime;
 rb=[string]$_.DiskReadBytesPersec; wb=[string]$_.DiskWriteBytesPersec; rc=[string]$_.DiskReadsPersec; wc=[string]$_.DiskWritesPersec;
 rt=[string]$_.AvgDisksecPerRead; wt=[string]$_.AvgDisksecPerWrite; rbase=[string]$_.AvgDisksecPerRead_Base; wbase=[string]$_.AvgDisksecPerWrite_Base;
 queue=$_.CurrentDiskQueueLength}
})
ConvertTo-Json -InputObject $out -Compress
'''

def collect():
    rows = usbdisks._ps(PERF, 8)
    return {'rows': rows or [], 'complete': rows is not None, 'time': time.time()}

def delta(old, new):
    """Return None on counter reset/change; don't draw missing samples as zero."""
    if old.get('name') != new.get('name') or old.get('device') != new.get('device'):
        return None
    try:
        freq = int(new['freq'])
        if freq <= 0 or freq != int(old['freq']): return None
        elapsed = (int(new['stamp'])-int(old['stamp']))/freq
        if not 0 < elapsed <= 20: return None
        diff = {k:int(new[k])-int(old[k]) for k in ('rb','wb','rc','wc','rbase','wbase')}
        if any(v < 0 for v in diff.values()): return None
        result = {'name':new['name'], 'seconds':elapsed, 'read_mbs':diff['rb']/elapsed/1e6,
                  'write_mbs':diff['wb']/elapsed/1e6, 'iops':(diff['rc']+diff['wc'])/elapsed,
                  'read_iops':diff['rc']/elapsed, 'write_iops':diff['wc']/elapsed,
                  'io_kib':(diff['rb']+diff['wb'])/max(diff['rc']+diff['wc'],1)/1024,
                  'queue':int(new.get('queue') or 0)}
        for mode in ('r','w'):
            # uint32 timer can wrap. If it decreases, report latency unknown:
            # a wrap and a device counter reset cannot be reliably distinguished here.
            ticks = int(new[mode+'t'])-int(old[mode+'t'])
            count = diff[mode+'base']
            result['read_ms' if mode=='r' else 'write_ms'] = ticks/freq/count*1000 if ticks >= 0 and count > 0 else None
        return result
    except (ValueError,TypeError,KeyError,ZeroDivisionError):
        return None

def assess(row, peak=0):
    speed=row['read_mbs']+row['write_mbs']
    # Rare metadata reads must not label an otherwise fast write stream stalled.
    latency=max([row.get(mode+'_ms') or 0 for mode in ('read','write')
                 if row.get(mode+'_iops',0) >= max(1,row['iops']*.1)] or [0])
    if row['queue'] and speed < .1:
        return 'waiting'  # requests pending, little progress; not proof of hardware failure
    if latency >= 50 and row['iops'] > 0:
        return 'latency'
    if row['iops'] >= 10 and 0 < row['io_kib'] <= 64 and speed < 10:
        return 'small_io'
    if speed < 1 and peak >= 10 and row['iops'] > 0:
        return 'drop'
    if row['iops'] == 0 and row['queue'] == 0:
        return 'idle'
    return 'active'

_guard=threading.RLock()
_stop=threading.Event()
_thread=None
_state={}

def history():
    return fsutil.load_json('transfer-monitor.json', {'sessions':[]})

def _persist():
    with _guard:
        record=copy.deepcopy(_state)
    if not record: return
    h=history()
    h['sessions']=[s for s in h.get('sessions',[]) if s.get('id') != record['id']][-7:]+[record]
    fsutil.save_json('transfer-monitor.json',h)

def snapshot():
    with _guard:
        return copy.deepcopy(_state)

def start(source='C', target='H', seconds=1800):
    global _thread, _state
    source=str(source).upper().rstrip(':\\'); target=str(target).upper().rstrip(':\\')
    if not re.fullmatch('[A-Z]',source) or not re.fullmatch('[A-Z]',target):
        raise ValueError('Indica letras de unidad, por ejemplo C y H.')
    with _guard:
        if _thread and _thread.is_alive(): raise ValueError('Ya se está observando una transferencia.')
        _stop.clear()
        _state={'id':uuid.uuid4().hex,'started':time.time(),'source':source,'target':target,
                'running':True,'frames':[],'events':[],'events_complete':False,'phase':'starting',
                'scope':'Contadores de todo el disco, todos los procesos. No mide archivos ni atribuye eventos históricos a series físicas.',
                'max_seconds':max(10,min(1800,int(seconds)))}
        _thread=threading.Thread(target=_run,daemon=True); _thread.start()
        return copy.deepcopy(_state)

def stop():
    _stop.set()
    return snapshot()

def _run():
    acquired=False
    try:
        acquired=dockdiag._lock.acquire(False)
        if not acquired: raise ValueError('Hay otra prueba/diagnóstico activo. Espera a que termine.')
        initial=dockdiag.isolated('events',15)
        seen={e['record'] for e in initial.get('events',[])}
        baseline_ok=bool(initial.get('complete')) and len(initial.get('events',[])) < 150
        with _guard: _state['events_complete']=baseline_ok
        previous={}; peaks={}; last_events=time.monotonic(); last_save=time.monotonic()
        deadline=time.monotonic()+_state['max_seconds']
        while not _stop.is_set() and time.monotonic()<deadline:
            cycle=time.monotonic()
            raw=dockdiag.isolated('perf',12)
            rows=[]
            if raw.get('complete'):
                for row in raw['rows']:
                    metric=delta(previous.get(row['name'],{}),row)
                    if metric:
                        peak=peaks.get(row['name'],0)
                        metric['signal']=assess(metric,peak)
                        peaks[row['name']]=max(peak,metric['read_mbs']+metric['write_mbs'])
                        rows.append(metric)
                previous={r['name']:r for r in raw['rows']}
            else:
                previous={}
            with _guard:
                _state['phase']='observing' if raw.get('complete') else 'unavailable'
                _state['frames'].append({'time':raw.get('time',time.time()),'rows':rows,'complete':bool(raw.get('complete')),
                                         'note':raw.get('error') or ('Primera muestra, contador reiniciado o unidad no visible' if not rows else '')})
                _state['frames']=_state['frames'][-450:]
            if time.monotonic()-last_events >= 15:
                ev=dockdiag.isolated('events',15)
                with _guard:
                    _state['events_complete']=_state['events_complete'] and bool(ev.get('complete')) and len(ev.get('events',[])) < 150
                    if baseline_ok:
                        _state['events']+= [e for e in ev.get('events',[]) if e['record'] not in seen]
                        _state['events']=_state['events'][-150:]
                    elif ev.get('complete'):
                        baseline_ok=True  # establish baseline, don't call old events new
                    seen.update(e['record'] for e in ev.get('events',[]))
                last_events=time.monotonic()
            if time.monotonic()-last_save>=30:
                _persist(); last_save=time.monotonic()
            _stop.wait(max(0,4-(time.monotonic()-cycle)))
        with _guard: _state['phase']='stopped'
        final=dockdiag.isolated('events',15)
        with _guard:
            _state['events_complete']=_state['events_complete'] and bool(final.get('complete')) and len(final.get('events',[])) < 150
            if baseline_ok:
                _state['events']=(_state['events']+[e for e in final.get('events',[]) if e['record'] not in seen])[-150:]
    except Exception as exc:
        with _guard: _state['error']=str(exc); _state['phase']='error'
    finally:
        if acquired: dockdiag._lock.release()
        with _guard: _state['running']=False; _state['finished']=time.time()
        _persist()

def export():
    from pathlib import Path
    record=snapshot() or (history().get('sessions') or [{}])[-1]
    import json
    path=Path(fsutil.app_data_dir())/('SpaceSweep-transfer-'+time.strftime('%Y%m%d-%H%M%S')+'.json')
    path.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    return str(path)
