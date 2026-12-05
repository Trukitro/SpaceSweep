"""Dock diagnostics: isolated I/O, persistent observations and conservative attribution.

Never flash firmware, repair filesystems or disable disks automatically.
Historical Windows disk numbers are NOT physical identities.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from . import fsutil, usbdisks, winapi
from .jobs import Cancelled

DOWNLOADS = 'https://sabrent.com/pages/downloads'
class OperationLock:
    """Serialize I/O across both the normal app and the dedicated Dock Lab window."""
    def __init__(self):
        self.local = threading.Lock()
        self.handle = None

    def acquire(self, blocking=True):
        if not self.local.acquire(blocking=blocking):
            return False
        if winapi.IS_WINDOWS:
            import ctypes as c
            k = c.WinDLL('kernel32', use_last_error=True)
            k.CreateMutexW.argtypes = [c.c_void_p, c.c_int, c.c_wchar_p]; k.CreateMutexW.restype = c.c_void_p
            k.WaitForSingleObject.argtypes = [c.c_void_p, c.c_uint]
            k.CloseHandle.argtypes = [c.c_void_p]
            self.handle = k.CreateMutexW(None, False, 'Local\\SpaceSweep.DockIO')
            if not self.handle or k.WaitForSingleObject(self.handle, 0) not in (0, 0x80):
                if self.handle: k.CloseHandle(self.handle)
                self.handle = None; self.local.release(); return False
        return True

    def release(self):
        if self.handle:
            import ctypes as c
            k = c.WinDLL('kernel32', use_last_error=True)
            k.ReleaseMutex.argtypes = [c.c_void_p]; k.CloseHandle.argtypes = [c.c_void_p]
            k.ReleaseMutex(self.handle); k.CloseHandle(self.handle); self.handle = None
        self.local.release()


_lock = OperationLock()
_state_lock = threading.Lock()
_latest = None
_session = uuid.uuid4().hex


def smart_path():
    choices = [Path(__file__).parent / 'vendor' / 'smartctl.exe',
               Path(os.environ.get('ProgramFiles', 'C:/Program Files')) / 'smartmontools/bin/smartctl.exe']
    return next((str(p) for p in choices if p.is_file()), None)


def parse_smart(data):
    attrs = {int(a['id']): a.get('raw', {}).get('value') for a in data.get('ata_smart_attributes', {}).get('table', [])}
    critical = {str(i): attrs.get(i) for i in (5, 187, 188, 194, 197, 198, 199)}
    serial = data.get('serial_number')
    status = 'unknown'
    if any((attrs.get(i) or 0) > 0 for i in (197, 198)) or data.get('smart_status', {}).get('passed') is False:
        status = 'bad'
    elif (attrs.get(5) or 0) > 0:
        status = 'warning'
    elif all(i in attrs for i in (5, 197, 198)):
        status = 'no_media_warning'
    logs = data.get('ata_smart_self_test_log', {})
    tests = logs.get('standard', {}).get('table', []) or logs.get('extended', {}).get('table', [])
    return {'status': status, 'model': data.get('model_name'), 'serial': serial,
            'identity': 'ata:' + serial if serial else None, 'attributes': critical,
            'temperature': data.get('temperature', {}).get('current', attrs.get(194)),
            'hours': data.get('power_on_time', {}).get('hours', attrs.get(9)),
            'sata': data.get('sata_version', {}), 'tests': tests[:3],
            'messages': [m.get('string', '') for m in data.get('smartctl', {}).get('messages', [])],
            'note': 'Sin alertas de sectores no garantiza toda la superficie. CRC SATA no mide el cable USB.'}


def _smart(number):
    exe = smart_path()
    if not exe:
        return {'status': 'unavailable', 'error': 'smartctl no está disponible en esta distribución.'}
    # Queries only. subprocess is inside the killable worker; bounded independently.
    p = subprocess.Popen([exe, '-i', '-H', '-A', '-l', 'selftest', '-j', '-d', 'sat', '/dev/pd' + str(int(number))],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        out, err = p.communicate(timeout=12)
    except subprocess.TimeoutExpired:
        p.kill()
        return {'status': 'timeout', 'error': 'SMART no respondió en 12 s. No prueba que el disco esté dañado.'}
    try:
        result = parse_smart(json.loads(out))
        if not result.get('serial'):
            result['error'] = '; '.join(result['messages']) or err.decode(errors='replace') or 'El puente no expone SMART.'
        return result
    except (ValueError, TypeError):
        return {'status': 'unavailable', 'error': 'El puente no devolvió SMART utilizable.'}


# CIM Win32 enumerates these docks even when the Storage service Get-Disk is stalled.
TOPOLOGY = r"""
$ErrorActionPreference='Stop'
$all=@()
foreach($d in Get-CimInstance Win32_DiskDrive) {
 $all += [pscustomobject]@{number=$d.Index; model=$d.Model; serial=$d.SerialNumber; size=$d.Size; disk_instance=$d.PNPDeviceID}
}
ConvertTo-Json -InputObject @($all) -Compress
"""
VOLUMES = r"""
$ErrorActionPreference='Stop'
$out=@()
foreach($d in Get-CimInstance Win32_DiskDrive) {
 foreach($p in Get-CimAssociatedInstance -InputObject $d -Association Win32_DiskDriveToDiskPartition) {
  foreach($v in Get-CimAssociatedInstance -InputObject $p -Association Win32_LogicalDiskToPartition) {
   $out += [pscustomobject]@{number=$d.Index; letter=$v.DeviceID.Substring(0,1); label=$v.VolumeName; fs=$v.FileSystem; size=$v.Size; free=$v.FreeSpace}
  }
 }
}
ConvertTo-Json -InputObject @($out) -Compress
"""
EVENTS = r"""
$ErrorActionPreference='SilentlyContinue'
$ev=Get-WinEvent -FilterHashtable @{LogName='System';StartTime=(Get-Date).AddMinutes(-15);Id=7,11,51,129,153,157} -MaxEvents 150 |
 Where-Object {$_.ProviderName -match '^(disk|storahci|stornvme|USBSTOR|UASPStor|Microsoft-Windows-StorPort)$'}
ConvertTo-Json -InputObject @($ev | ForEach-Object {[pscustomobject]@{record=$_.RecordId;id=$_.Id;time=$_.TimeCreated.ToString('s');provider=$_.ProviderName;msg=$_.Message}}) -Compress
"""


def _topology():
    chains = {d: usbdisks.device_chain(d) for d in usbdisks.usb_storage_devices()}
    disks = usbdisks._ps(TOPOLOGY, 10)
    volumes = usbdisks._ps(VOLUMES, 10)
    rows = []
    from .dockbench import volume_id
    for d in disks or []:
        chain = usbdisks.device_chain(d['disk_instance'])
        # UASP can insert an extra SCSI node: find the actual USB storage bridge.
        start = next((i for i,c in enumerate(chain) if c.get('id') in chains), None)
        if start is None:
            continue
        d['chain'] = chain[start:]
        d['volumes'] = [v | {'volume_id': volume_id(v['letter'] + ':\\')} for v in volumes or [] if v['number'] == d['number']]
        rows.append(d)
    cache = {}
    def ports(h):
        if h not in cache:
            cache[h] = usbdisks.hub_ports(h)
        return cache[h]
    docks = usbdisks.build_docks(chains, rows, ports, {'by_disk': {}, 'unmapped': 0, 'recent': 0, 'recent_last': None})
    return {'docks': docks, 'complete': disks is not None and volumes is not None,
            'suspend': usbdisks.selective_suspend()}


def worker_main(request, output):
    try:
        req = json.loads(Path(request).read_text(encoding='utf-8'))
        op = req.pop('op')
        if op == 'topology':
            result = _topology()
        elif op == 'events':
            events = usbdisks._ps(EVENTS, 10)
            result = {'events': events or [], 'complete': events is not None}
        elif op == 'smart':
            result = _smart(req['number'])
        elif op == 'bench':
            from .dockbench import run
            result = run(**req)
        elif op == 'perf':
            from .transfermon import collect
            result = collect()
        else:
            raise ValueError('Operación desconocida')
    except Exception as exc:
        result = {'error': str(exc)}
    Path(output).write_text(json.dumps(result, ensure_ascii=False), encoding='utf-8')


def isolated(op, timeout=35, job=None, **kwargs):
    with tempfile.TemporaryDirectory(prefix='SpaceSweep-dock-') as folder:
        inp, out = Path(folder)/'in.json', Path(folder)/'out.json'
        inp.write_text(json.dumps({'op': op, **kwargs}), encoding='utf-8')
        cmd = [sys.executable] if getattr(sys, 'frozen', False) else [sys.executable, '-m', 'spacesweep']
        p = subprocess.Popen(cmd + ['--dock-worker', str(inp), str(out)],
                             cwd=str(Path(__file__).resolve().parent.parent),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        deadline = time.monotonic() + timeout
        try:
            while p.poll() is None and time.monotonic() < deadline:
                if job:
                    job.check()
                time.sleep(.1)
            if p.poll() is None:
                return {'error': 'Tiempo máximo agotado. No se pudo completar la consulta.', 'status': 'timeout'}
            if not out.exists():
                return {'error': 'El proceso de diagnóstico terminó sin resultado.'}
            return json.loads(out.read_text(encoding='utf-8'))
        finally:
            if p.poll() is None:
                # /T also stops a nested PowerShell/smartctl query; bounded, no indefinite wait.
                try:
                    subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], timeout=3,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                except (OSError, subprocess.TimeoutExpired):
                    p.kill()


def fingerprint(snapshot):
    return sorted((d['id'], k.get('instance'), k['number'], tuple(sorted(v.get('volume_id') or '' for v in k['volumes'])))
                  for d in snapshot.get('docks', []) for k in d['disks'])


def history():
    with _state_lock:
        return fsutil.load_json('dock-diagnostics.json', {'observations': [], 'benchmarks': [], 'models': {}})


def _save(state):
    with _state_lock:
        fsutil.save_json('dock-diagnostics.json', state)


def scan(job, smart=True):
    global _latest
    if not _lock.acquire(blocking=False):
        raise ValueError('Ya hay un diagnóstico o prueba en marcha.')
    try:
        job.update(current='Conexiones y volúmenes', progress=-1)
        result = isolated('topology', 35, job)
        if 'docks' not in result:
            raise RuntimeError(result.get('error', 'No se pudo consultar la topología'))
        ev = isolated('events', 15, job)
        result.update(time=time.time(), session=_session, smart_collected=bool(smart), events=ev.get('events', []), events_complete=ev.get('complete', False))
        result['mapping_changed'] = _latest is None or fingerprint(_latest) != fingerprint(result)
        # Events are system evidence, not a verdict against current disk numbers. Do not attach old events to disks.
        result['event_note'] = 'Eventos del sistema en 15 min; números históricos no identifican discos físicos tras reconectar.'
        for dock in result['docks']:
            for disk in dock['disks']:
                job.check()
                job.update(current='SMART: disco ' + str(disk['number']))
                disk['smart'] = isolated('smart', 16, job, number=disk['number']) if smart else {'status': 'not_queried'}
                s = disk['smart']
                disk['identity'] = s.get('identity')
                disk['identity_note'] = 'Serie ATA' if disk['identity'] else 'Identidad física pendiente; no usar la serie del puente como serie del disco.'
        # If the dock was hot-swapped during SMART collection, reject stale physical identity assignments.
        if smart:
            check = isolated('topology', 35, job)
            if not check.get('complete'):
                result['complete'] = False
                result['verification_error'] = 'No se pudo verificar la topología al finalizar. SMART corresponde al instante consultado; actualiza antes de probar.'
            elif fingerprint(check) != fingerprint(result):
                result['complete'] = False
                result['verification_error'] = 'Cambió la conexión durante la lectura. Repite el diagnóstico.'
                for dock in result['docks']:
                    for disk in dock['disks']:
                        disk['smart'] = {'status': 'unknown', 'error': result['verification_error']}
                        disk['identity'] = None
        for dock in result['docks']:
            dock['assessment'] = verdict(dock)
        state = history()
        catalog = state.setdefault('volume_catalog', {})
        for dock in result['docks']:
            for disk in dock['disks']:
                s = disk['smart']
                for volume in disk['volumes']:
                    vid = volume.get('volume_id')
                    if not vid:
                        continue
                    if result.get('complete') and s.get('identity'):
                        catalog[vid] = {'model': s.get('model'), 'serial': s.get('serial'), 'time': result['time']}
                    elif vid in catalog:
                        disk['known_identity'] = catalog[vid]
        result['models'] = state.get('models', {})
        state['observations'] = (state.get('observations', []) + [result])[-60:]
        _save(state)
        _latest = result
        return result
    finally:
        _lock.release()


def aggregate(results, together):
    totals = {}
    for phase in ('write', 'read'):
        parts = [r['phases'][phase] for r in results if not r.get('error') and phase in r.get('phases', {})]
        if together and parts:
            elapsed = max(p['end'] for p in parts) - min(p['start'] for p in parts)
            totals[phase] = round(sum(p['bytes'] for p in parts) / 1e6 / max(elapsed, .001), 1)
        else:
            totals[phase] = None  # sum of sequential rates is NOT shared-link throughput
    return totals


def verdict(dock):
    """Evidence-backed next actions, not guessed root causes."""
    findings = []
    disks = dock.get('disks', [])
    affected = [k for k in disks if k.get('smart', {}).get('status') in ('bad', 'warning')]
    if affected:
        findings.append({'level': 'bad', 'text': 'SMART muestra alertas de sectores: respalda y prueba fuera del dock antes de retirar.',
                         'evidence': [k.get('identity') or 'Disco ' + str(k['number']) for k in affected]})
    unknown = [k for k in disks if k.get('smart', {}).get('status') in ('timeout', 'unknown', 'unavailable')]
    if unknown:
        findings.append({'level': 'warn', 'text': 'No se pudo determinar la salud a través de este puente. Prueba una unidad en otro adaptador; no declares dañados estos discos.',
                         'evidence': [k.get('smart', {}).get('status') for k in unknown]})
    if dock.get('speed') == 'high' and (dock.get('port') or {}).get('ss_capable'):
        findings.append({'level': 'warn', 'text': 'Enlace limitado a USB 2. Compara puerto directo y cable USB 3 antes de juzgar velocidad del disco.', 'evidence': ['EX_V2: SuperSpeed capaz, no activo']})
    if not findings:
        findings.append({'level': 'info', 'text': 'No hay una causa física demostrada. Compara lectura individual y simultánea, eventos nuevos y otra conexión.', 'evidence': []})
    return findings


def benchmark(job, dock_id, roots, mb=64, together=False, write=False):
    if not _lock.acquire(blocking=False):
        raise ValueError('Ya hay un diagnóstico o prueba en marcha.')
    try:
        baseline = _latest
        if not baseline or not baseline.get('complete') or time.time() - baseline['time'] > 300:
            raise ValueError('Actualiza el diagnóstico completo antes de probar.')
        if write and not baseline.get('smart_collected'):
            raise ValueError('Pulsa Identificar + SMART antes de una prueba de escritura.')
        fresh = isolated('topology', 35, job)
        if not fresh.get('complete') or fingerprint(fresh) != fingerprint(baseline):
            raise ValueError('Cambió la conexión. Repite el diagnóstico antes de probar.')
        dock = next((d for d in baseline['docks'] if d['id'] == dock_id), None)
        if not dock:
            raise ValueError('Dock desconectado')
        targets = []
        for disk in dock['disks']:
            for v in disk['volumes']:
                root = v['letter'] + ':\\'
                if root in roots:
                    if disk.get('smart', {}).get('status') in ('bad', 'warning'):
                        raise ValueError('Hay alertas de sectores. Respalda los datos antes de pruebas de carga.')
                    targets.append({'root': root, 'volume_id': v.get('volume_id'), 'size': disk['size'],
                                    'identity': disk.get('identity'), 'number': disk['number']})
                    break  # at most one volume per physical disk
        if not targets or len(targets) != len(set(roots)):
            raise ValueError('Selecciona una unidad por disco de este dock.')
        before = isolated('events', 15, job)
        if write and (not before.get('complete') or any(_event_number(e) is None or _event_number(e) in {t['number'] for t in targets} for e in before.get('events', []))):
            raise ValueError('Escritura bloqueada: hay errores recientes o no se pudieron consultar. Usa aislamiento y lectura primero.')
        results = []
        start = time.time()
        def one(t):
            return isolated('bench', 100, job, target=t, mb=max(16, min(1024, int(mb))), write=bool(write))
        if together:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=min(8, len(targets))) as pool:
                futures = [(t, pool.submit(one, t)) for t in targets]
                for t, f in futures:
                    job.update(current=t['root'])
                    results.append({'root': t['root'], **f.result()})
        else:
            for t in targets:
                job.check(); job.update(current=t['root'])
                r = {'root': t['root'], **one(t)}; results.append(r)
                if r.get('error'):
                    break
        after = isolated('events', 15, job)
        ids = {e['record'] for e in before.get('events', [])}
        result = {'time': start, 'dock': dock_id, 'together': bool(together), 'write': bool(write), 'mb': mb,
                  'results': results, 'totals': aggregate(results, together),
                  'new_events': [e for e in after.get('events', []) if e['record'] not in ids],
                  'events_complete': before.get('complete', False) and after.get('complete', False),
                  'note': 'Velocidad medida, no máximo garantizado. Eventos nuevos son del sistema; no prueban la causa.'}
        state = history(); state['benchmarks'] = (state.get('benchmarks', []) + [result])[-40:]; _save(state)
        return result
    finally:
        _lock.release()


def _event_number(e):
    import re
    m = re.search(r'(?:Harddisk|Disk )(\d+)', e.get('msg', ''))
    return int(m.group(1)) if m else None


def save_model(dock_id, model):
    import re
    model = str(model).strip().upper()
    if model and not re.fullmatch(r'[A-Z0-9-]{3,32}', model):
        raise ValueError('Escribe el modelo de la etiqueta, por ejemplo DS-U3B4.')
    state = history(); state.setdefault('models', {})[dock_id] = model; _save(state)
    return {'model': model, 'url': DOWNLOADS, 'status': 'Verificar coincidencia exacta en el catálogo oficial; no se ha certificado firmware compatible.'}


def export_report():
    path = Path(fsutil.app_data_dir()) / ('SpaceSweep-dock-report-' + time.strftime('%Y%m%d-%H%M%S') + '.json')
    path.write_text(json.dumps(history(), ensure_ascii=False, indent=2), encoding='utf-8')
    return str(path)
