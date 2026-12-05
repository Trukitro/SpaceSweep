"use strict";
S.transfer={data:null,timer:null,polling:false,source:'C',target:'H'};
const transferSignals={
 active:['Actividad de disco','Disk activity'], idle:['Sin E/S: pausa de la aplicación, caché o fin de copia; no prueba un fallo','No I/O: application pause, cache or copy finished; not proof of failure'],
 small_io:['Muchas E/S pequeñas: compatible con archivos pequeños/metadatos; no mide tamaño de archivos','Many small I/Os: consistent with small files/metadata; does not measure file size'],
 latency:['Latencia elevada: revisar carga, búsquedas y errores coincidentes','High latency: check load, seeks and coincident errors'],
 waiting:['Solicitudes pendientes con poco progreso: revisar eventos y repetir con otra conexión','Pending requests with little progress: check events and compare another connection'],
 drop:['Caída respecto al pico de esta sesión; causa no determinada','Drop from this session’s peak; cause undetermined']};
function transferGraph(frames,name) {
 const pts=frames.slice(-90).map(f=>({t:f.time,r:f.rows.find(r=>r.name===name)}));
 const max=Math.max(1,...pts.flatMap(p=>p.r?[p.r.read_mbs,p.r.write_mbs]:[]));
 const first=pts[0]?.t||0,span=Math.max(1,(pts.at(-1)?.t||0)-first);
 const line=key=>{let pen=false;return pts.map(p=>{if(!p.r){pen=false;return '';}const cmd=pen?'L':'M';pen=true;return `${cmd}${(10+(p.t-first)/span*580).toFixed(1)},${(100-p.r[key]/max*85).toFixed(1)}`;}).join(' ');};
 return `<svg viewBox="0 0 600 125" role="img" aria-label="${esc(dt('Lectura y escritura en MB/s','Read and write MB/s'))}" style="width:100%;max-height:145px;background:var(--bg);border-radius:6px"><path d="M10 100H590" fill="none" stroke="currentColor" opacity=".2"/><path d="${line('read_mbs')}" fill="none" stroke="#42c7bc" stroke-width="2"/><path d="${line('write_mbs')}" fill="none" stroke="#ffae55" stroke-width="2"/><text x="10" y="12" fill="currentColor" font-size="10">${max.toFixed(1)} MB/s</text><text x="10" y="118" fill="currentColor" font-size="10">${Math.round(span)} s · ${dt('verde: lectura / naranja: escritura','green: read / orange: write')}</text></svg>`;
}
function renderTransfer() {
 const box=$('#transferPanel');if(!box)return;
 const state=S.transfer.data||{},run=state.running,frames=state.frames||[],last=frames.at(-1),rows=last?.rows||[];
 const source=state.source||S.transfer.source,target=state.target||S.transfer.target;
 const relevant=rows.filter(r=>r.name.split(' ').some(v=>v===source+':'||v===target+':'));
 let html=`<div class="card"><h2>${dt('Observar una copia real','Observe a real copy')}</h2><p>${dt('Monitor pasivo: no copia archivos, no ejecuta SMART y bloquea las pruebas de carga mientras observa. Contadores de todo el disco, incluidos otros programas; no son la velocidad exacta del Explorador.','Passive monitor: no file copies or SMART commands; stress tests are blocked while observing. Whole-disk counters include other programs, not Explorer’s exact transfer rate.')}</p>
 <div class="row"><label>${dt('Origen','Source')} <input id="transferSource" maxlength="2" style="width:55px" value="${esc(source)}" ${run?'disabled':''}></label> → <label>${dt('Destino','Destination')} <input id="transferTarget" maxlength="2" style="width:55px" value="${esc(target)}" ${run?'disabled':''}></label>
 <button class="btn primary" data-act="transfer-start" ${run?'disabled':''}>${dt('Observar copia (30 min máx.)','Observe copy (30 min max.)')}</button><button class="btn" data-act="transfer-stop" ${run?'':'disabled'}>${dt('Detener','Stop')}</button><button class="btn" data-act="transfer-export">${dt('Exportar captura','Export capture')}</button></div>
 <p class="small muted">${dt('Muestras cada ~4 s; consultas lentas y cortes entre muestras limitan la precisión. Conserva 8 sesiones. La captura se detiene al cerrar el proceso.','Samples approximately every 4 s; slow queries and gaps limit precision. Keeps 8 sessions. Recording stops when the process closes.')}</p>
 <div id="transferLive">`;
 if(state.started) html+=`<p>${esc(dockTime(state.started))} · ${run?dt('Observando','Observing'):dt('Captura detenida','Capture stopped')} · ${frames.length} ${dt('muestras','samples')}</p>`;
 if(state.error)html+=`<p class="note warn">${esc(state.error)}</p>`;
 if(!relevant.length)html+=`<p>${dt('Esperando dos muestras válidas de origen y destino. La ausencia de contadores no significa 0 MB/s ni desconexión.','Waiting for two valid source/target samples. Missing counters do not mean 0 MB/s or a disconnect.')}</p>`;
 relevant.forEach(r=>{
  const signal=transferSignals[r.signal]||transferSignals.active;
  html+=`<h3>${esc(r.name)}</h3>${transferGraph(frames,r.name)}<div class="tbl-wrap"><table><thead><tr><th>${dt('Lectura / escritura','Read / write')} MB/s</th><th>IOPS</th><th>${dt('E/S media','Average I/O')} KiB</th><th>${dt('Latencia lectura / escritura','Read / write latency')} ms</th><th>${dt('Cola actual','Current queue')}</th></tr></thead><tbody><tr><td>${r.read_mbs.toFixed(2)} / ${r.write_mbs.toFixed(2)}</td><td>${r.iops.toFixed(1)}</td><td>${r.io_kib.toFixed(1)}</td><td>${r.read_ms?.toFixed(1)??'—'} / ${r.write_ms?.toFixed(1)??'—'}</td><td>${r.queue}</td></tr></tbody></table></div><p>${esc(dt(...signal))}</p>`;
 });
 if(frames.length) {
  const names=[...new Set(frames.flatMap(f=>f.rows.map(r=>r.name)))].filter(n=>n.split(' ').some(v=>v===source+':'||v===target+':'));
  html+=`<details><summary>${dt('Señales durante toda la captura','Signals across the recording')}</summary>${names.map(n=>{const list=frames.flatMap(f=>f.rows.filter(r=>r.name===n)),counts={};list.forEach(r=>counts[r.signal]=(counts[r.signal]||0)+1);return `<p><b>${esc(n)}</b>: ${Object.entries(counts).map(([k,v])=>`${v} × ${esc(dt(...transferSignals[k]))}`).join(' · ')}</p>`;}).join('')}</details>`;
 }
 html+=`<p>${dt('Eventos nuevos de Windows durante la captura (sistema completo)','New Windows events during recording (whole system)')}: ${(state.events||[]).length}. ${state.events_complete?dt('Consultas disponibles hasta la última muestra de eventos.','Queries available through last event sample.'):dt('Cobertura incompleta: no equivale a cero errores.','Incomplete coverage does not mean zero errors.')}</p><details><summary>${dt('Ver eventos','View events')}</summary>${(state.events||[]).map(e=>`<p class="small">${esc(e.time)} · ${e.id} · ${esc(e.msg)}</p>`).join('')}</details>
 <p class="small">${dt('Cómo interpretarlo: muchas E/S pequeñas pueden limitar MB/s aunque no haya fallo. Cola y latencia elevadas muestran espera, pero no separan cable, dock, disco, antivirus o carga. Un evento coincidente es evidencia adicional; para atribuir la causa hay que cambiar una sola variable y repetir.','Interpretation: small I/Os can limit MB/s without a failure. Queue and latency show waiting but cannot distinguish cable, dock, disk, antivirus or load. A coincident event adds evidence; isolate one variable and repeat to determine the cause.')}</p></div></div>`;
 // Do not replace editable fields on idle polling.
 if(!run && box.contains(document.activeElement))return;
 box.innerHTML=html;
}
async function pollTransfer(){if(S.transfer.polling)return;S.transfer.polling=true;try{const r=await api('transfer_status');if(r.id)S.transfer.data=r;renderTransfer();if(r.id&&!r.running&&S.transfer.timer){clearInterval(S.transfer.timer);S.transfer.timer=null;}}catch(e){fail(e);clearInterval(S.transfer.timer);S.transfer.timer=null;}finally{S.transfer.polling=false;}}
Object.assign(ACTIONS,{
 'transfer-start':async()=>{try{if(S.dock.busy)throw Error(dt('Espera a que termine la prueba activa.','Wait for the active test.'));if(S.dock.timer){clearInterval(S.dock.timer);S.dock.timer=null;}
  S.transfer.source=$('#transferSource').value;S.transfer.target=$('#transferTarget').value;
  S.transfer.data=await api('transfer_start',S.transfer.source,S.transfer.target,1800);
  if(S.transfer.timer)clearInterval(S.transfer.timer);S.transfer.timer=setInterval(pollTransfer,1500);renderTransfer();
 }catch(e){fail(e);}},
 'transfer-stop':async()=>{try{S.transfer.data=await api('transfer_stop');renderTransfer();}catch(e){fail(e);}},
 'transfer-export':async()=>{try{toast(await api('transfer_export'));}catch(e){fail(e);}}
});
BOOT_HOOKS.push(async()=>{const live=await api('transfer_status');const stored=(await api('transfer_history')).sessions?.at(-1);S.transfer.data=live.id?live:(stored?{...stored,running:false}:null);if(live.running)S.transfer.timer=setInterval(pollTransfer,1500);renderTransfer();});
