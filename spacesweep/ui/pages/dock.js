"use strict";
// Dedicated dock lab. All slow work is a cancellable, bounded backend job.
S.dock = {res:null, history:{observations:[],benchmarks:[]}, busy:false, timer:null};
const dt = (es,en) => S.lang === 'en' ? en : es;
const dockTime = n => new Date(n*1000).toLocaleString();
function dockHealth(s={}) {
  const labels = {bad:dt('Alertas de daño: respaldar','Media warning: back up'),warning:dt('Sectores reasignados: revisar','Reallocated sectors: review'),
    no_media_warning:dt('Sin alertas de sectores','No media warnings'),timeout:dt('SMART no responde','SMART timed out'),
    unknown:dt('Salud no determinada','Health unknown'),not_queried:dt('SMART no consultado','SMART not queried'),unavailable:dt('SMART no disponible','SMART unavailable')};
  return `<span class="badge ${s.status==='bad'?'b-danger':s.status==='no_media_warning'?'b-safe':'b-warn'}">${esc(labels[s.status]||labels.unknown)}</span>`;
}
function renderDock() {
  const box=$('#page-dock'); if(!box) return;
  if((S.dock.busy && $('#dockTask')) || (S.fc?.busy && $('#fcTask')) || (S.rep?.busy && $('#repTask'))) return;  // never detach a running job's progress box
  box.innerHTML=head(dt('Diagnóstico del dock','Dock diagnostics'),dt('Identidad, salud, velocidad y estabilidad. Una prueba controlada a la vez; ningún disco se repara ni se apaga automáticamente.','Identity, health, speed and stability. One controlled test at a time; no automatic repairs or disk shutdowns.'))+
    `<div class="card"><div class="row"><button class="btn primary" data-act="dock-scan">${dt('Identificar + SMART','Identify + SMART')}</button>
    <button class="btn" data-act="dock-monitor">${S.dock.timer?dt('Detener monitor','Stop monitoring'):dt('Monitorizar conexiones','Monitor connections')}</button>
    <button class="btn" data-act="dock-export">${dt('Exportar evidencia','Export evidence')}</button><span class="grow"></span>
    <span class="small muted">${dt('Monitor cada 30 s; historial local, incluso entre reinicios. No detecta cortes entre muestras.','Monitor every 30 s; local history across restarts. Gaps between samples may be missed.')}</span></div></div>
    <div id="repairPanel"></div><div id="fastcopyPanel"></div><div id="transferPanel"></div><div id="dockTask" class="task hidden"></div><div id="dockBody"></div>`;
  renderDockBody();
  if(typeof renderRepair==='function') renderRepair();
  if(typeof renderFastcopy==='function') renderFastcopy();
  if(typeof renderTransfer==='function') renderTransfer();
}
function renderDockBody() {
  const box=$('#dockBody'); if(!box) return;
  const r=S.dock.res, hist=S.dock.history;
  let html='';
  if(!r) html+=`<div class="card">${dt('Pulsa Identificar + SMART. Ejecuta como administrador para acceder a SMART y lectura física.','Click Identify + SMART. Run as administrator for SMART and raw reads.')}</div>`;
  if(r) {
    html+=`<div class="card"><b>${dt('Última observación','Last observation')}: ${esc(dockTime(r.time))}</b>
      <p>${r.complete?dt('Topología consultada.','Topology collected.'):dt('Consulta incompleta: no se habilitan pruebas hasta identificar las unidades.','Incomplete query: tests require identified volumes.')}
      ${r.mapping_changed?dt('Nueva sesión o cambio de conexión: no se trasladan errores antiguos a los discos actuales.','New session or connection change: old errors are not assigned to current disks.'):''}</p>${r.verification_error?`<p class="note warn">${esc(r.verification_error)}</p>`:''}
      <p class="small muted">${dt('Suspensión selectiva USB (corriente / batería)','USB selective suspend (AC / battery)')}: ${r.suspend?`${r.suspend.ac?'ON':'OFF'} / ${r.suspend.dc?'ON':'OFF'}`:'—'}</p></div>`;
    if(!r.docks.length) html+=`<div class="card">${dt('No hay docks USB detectados.','No USB docks detected.')}</div>`;
    r.docks.forEach((d,di)=>{
      const model=r.models?.[d.id]||'';
      html+=`<div class="card"><div class="row"><h2 class="grow">${esc(model||d.bridge)} <span class="small muted">${esc(d.vid)}:${esc(d.pid)}</span></h2>${spBadge(d.speed)}<span class="badge b-muted">${d.uasp?'UASP':'BOT / USBSTOR'}</span></div>
        <p class="small muted">${esc(d.path.map(x=>x.name).join(' → '))} → ${esc(d.bridge)} · ${dt('Puerto lógico','Logical port')} ${d.port_number??'?'}</p>
        <p>${dt('El enlace se comparte entre las bahías. Sus Gbps no equivalen a la velocidad de cada disco.','The bays share the link. Its Gbps are not each disk’s throughput.')}</p>
        ${(d.assessment||[]).map(a=>`<div class="note ${a.level==='info'?'':'warn'}"><div>${esc(a.text)}${a.evidence.length?`<div class="small muted">${esc(a.evidence.join(' · '))}</div>`:''}</div></div>`).join('')}
        ${d.speed==='high' && d.port?.ss_capable?`<div class="note warn">${dt('Funciona a USB 2 aunque admite USB 3. Prueba cable USB 3 y puerto directo; cambia una sola cosa por vez.','Running at USB 2 despite USB 3 capability. Try a USB 3 cable and direct port; change one thing at a time.')}</div>`:''}
        <div class="tbl-wrap"><table><thead><tr><th></th><th>${dt('Unidad / bahía lógica','Drive / logical bay')}</th><th>${dt('Modelo y serie física','Physical model and serial')}</th><th>SMART</th><th>${dt('Sectores 05 / C5 / C6','Sectors 05 / C5 / C6')}</th><th>°C / h</th></tr></thead><tbody>`;
      d.disks.forEach(k=>{const v=k.volumes?.[0],s=k.smart||{},a=s.attributes||{},known=k.known_identity||{};
        html+=`<tr><td>${v?`<input type="checkbox" data-dockroot="${di}" value="${esc(v.letter+':\\')}" checked ${r.complete?'':'disabled'}>`:''}</td>
          <td><b>${esc(k.volumes.map(v=>v.letter+':').join(' '))||'—'}</b><div class="small">#${k.number} · ${esc(k.model)} · ${size(k.size)}</div></td>
          <td>${esc(s.model||known.model||dt('No expuesto por el puente','Not exposed by bridge'))}<div class="mono small">${esc(s.serial||known.serial||dt('Serie física desconocida','Physical serial unknown'))}</div>${!s.serial&&known.serial?`<div class="small muted">${dt('Recordado por volumen; verificar etiqueta. Un clon puede compartir identidad de volumen.','Remembered by volume; check label. A clone can share volume identity.')}</div>`:''}</td>
          <td>${dockHealth(s)}${s.error?`<details><summary>${dt('Detalle','Details')}</summary>${esc(s.error)}</details>`:''}</td>
          <td>${a['5']??'—'} / ${a['197']??'—'} / ${a['198']??'—'}<div class="small muted">Timeout: ${a['188']??'—'} · CRC SATA: ${a['199']??'—'}</div></td>
          <td>${s.temperature??'—'} / ${s.hours??'—'}</td></tr>`;
      });
      html+=`</tbody></table></div><p class="small muted">${dt('DISK00… identifica una bahía lógica, no necesariamente su posición física. SMART desconocido no significa sano ni dañado. Los contadores son históricos.','DISK00… identifies a logical bay, not necessarily its physical position. Unknown SMART is neither healthy nor failed. Counters are historical.')}</p>
        <div class="row"><select id="dockMb${di}"><option value="64">64 MiB</option><option value="256">256 MiB</option><option value="1024">1 GiB</option></select>
        <select id="dockMode${di}"><option value="read">${dt('Solo lectura','Read only')}</option><option value="write">${dt('Escritura + lectura verificada','Write + verified read')}</option></select>
        <button class="btn" data-act="dock-bench" data-di="${di}" data-all="0">${dt('Uno por uno','One at a time')}</button>
        <button class="btn" data-act="dock-bench" data-di="${di}" data-all="1">${dt('Simultáneos','Simultaneous')}</button></div>
        <p class="small muted">${dt('Solo lectura: muestra tres zonas del disco. Escritura: archivo temporal nuevo, nunca archivos existentes; se verifica y elimina al cerrar. Se bloquea ante alertas de sectores o errores recientes.','Read only samples three disk regions. Write mode uses a new temporary file, verifies it and deletes it on close; it is blocked by media warnings or recent errors.')}</p>
        <details><summary>${dt('Modelo, firmware y soporte oficial','Model, firmware and official support')}</summary><p>${dt('El VID/PID identifica el chip, no el modelo ni la revisión del Sabrent. Ningún firmware está validado solo por ese dato.','VID/PID identifies the chip, not the Sabrent model or revision. It cannot establish firmware compatibility.')}</p>
        <div class="row"><input id="dockModel${di}" placeholder="DS-U3B4" value="${esc(model)}"><button class="btn" data-act="dock-model" data-di="${di}">${dt('Guardar modelo de etiqueta','Save label model')}</button><button class="btn" data-act="dock-downloads">Sabrent Downloads ↗</button></div>
        ${model==='DS-4SSD'?`<p>${dt('Revisión del catálogo oficial: 05-12-2026. Se encontró el manual DS-4SSD, sin firmware compatible confirmado. DS-4SSD no figura entre los modelos de Jmicron Enclosures FW Update Tool. El USBSTOR observado es el controlador de almacenamiento de Windows; Rocket Control Panel y Secure Erase se listan para otros productos. No se instaló ninguna actualización.','Official catalog checked: 2026-12-05. DS-4SSD manual found; compatible firmware not confirmed. DS-4SSD is not listed for Jmicron Enclosures FW Update Tool. The observed USBSTOR is the Windows storage driver; Rocket Control Panel and Secure Erase list other products. No updates installed.')}</p>`:''}
        <p>${dt('Busca el modelo exacto y su revisión. Drivers de DisplayLink, red o SSD y firmware de otros docks no son reparaciones para este equipo. No se flashea desde esta herramienta.','Match exact model and revision. DisplayLink, network or SSD drivers and other docks’ firmware are not fixes for this device. This tool does not flash firmware.')}</p></details></div>`;
    });
    html+=`<div class="card"><h2>${dt('Evidencia de Windows','Windows evidence')}</h2><p>${dt('Últimos 15 minutos, todo el sistema. No se atribuyen a un disco físico ni demuestran por sí solos un cable o disco dañado.','Last 15 minutes, system-wide. These are not attributed to a physical disk and do not by themselves prove a faulty disk or cable.')}</p>
      ${!r.events_complete?`<p class="note warn">${dt('Registro no disponible; no equivale a cero errores.','Event log unavailable; this does not mean zero errors.')}</p>`:''}
      <details><summary>${(r.events||[]).length} ${dt('eventos','events')}</summary>${(r.events||[]).slice(0,30).map(e=>`<p class="small"><b>${esc(e.time)} · ${e.id}</b> ${esc(e.msg)}</p>`).join('')}</details></div>`;
  }
  html+=`<div class="card"><h2>${dt('Resultados de velocidad','Speed results')}</h2><p>${dt('Media y pico medidos, no máximo garantizado. Compara el mismo tamaño, cable y puerto. El total simultáneo se calcula por bytes y tiempo compartido; no sumando pruebas secuenciales.','Measured average and peak, not a guaranteed maximum. Compare equal sizes, cable and port. Concurrent total uses bytes and shared elapsed time, never a sum of sequential tests.')}</p>`;
  html+=(hist.benchmarks||[]).slice(-8).reverse().map(b=>`<details open><summary>${esc(dockTime(b.time))} · ${b.together?dt('Simultáneo','Concurrent'):dt('Individual','Sequential')} · ${b.mb} MiB</summary>
    <div class="tbl-wrap"><table><thead><tr><th>${dt('Disco','Disk')}</th><th>${dt('Lectura media / pico MB/s','Read average / peak MB/s')}</th><th>${dt('Escritura media / pico MB/s','Write average / peak MB/s')}</th><th>${dt('Resultado','Result')}</th></tr></thead><tbody>
    ${b.results.map(x=>`<tr><td>${esc(x.root)}<div class="small">${esc(x.identity||dt('Serie desconocida en esta prueba','Unknown serial in this test'))}</div></td><td>${x.phases?.read?.mbs??'—'} / ${x.phases?.read?.peak_mbs??'—'}</td><td>${x.phases?.write?.mbs??'—'} / ${x.phases?.write?.peak_mbs??'—'}</td><td>${esc(x.error|| (x.verified?dt('Datos verificados','Data verified'):dt('Lectura completada','Read completed')))}</td></tr>`).join('')}
    </tbody></table></div>${b.together?`<p>${dt('Total efectivo lectura / escritura','Effective total read / write')}: ${b.totals.read??'—'} / ${b.totals.write??'—'} MB/s</p>`:''}
    <p class="small">${dt('Eventos nuevos del sistema durante la prueba','New system events during test')}: ${b.events_complete?b.new_events.length:dt('consulta incompleta','incomplete query')}</p></details>`).join('')||dt('Sin mediciones todavía.','No measurements yet.');
  html+=`</div><div class="card"><h2>${dt('Aislar la causa','Isolate the cause')}</h2><ol>
    <li>${dt('Detén copias y expulsa antes de mover conexiones. Prueba un disco identificado, en la misma bahía, sin cambiar otras variables.','Stop copies and eject before changing connections. Test one identified disk in the same bay, without changing other variables.')}</li>
    <li>${dt('Si funciona solo y falla al añadir discos, investiga alimentación, dock y enlace compartido; no es prueba concluyente de cuál falla.','If it works alone but fails when disks are added, investigate power, dock and shared link; this is not conclusive attribution.')}</li>
    <li>${dt('Si el fallo sigue a la misma serie en otro adaptador, investiga el disco. Si solo aparece en una bahía, investiga esa bahía.','If failure follows the same serial to another adapter, investigate that disk. If confined to one bay, investigate the bay.')}</li>
    <li>${dt('Cambia cable, luego puerto directo, luego fuente compatible: una variable por prueba. Compara errores nuevos y SMART, no solo MB/s.','Change cable, then direct port, then compatible power supply: one variable per test. Compare new errors and SMART, not just MB/s.')}</li>
    <li>${dt('Para cortes al reanudar: registra una prueba antes/después. La suspensión USB es una hipótesis, no una causa demostrada. Puedes probar su ajuste reversible en Discos USB.','For resume failures: record before/after observations. USB suspension is a hypothesis, not a proven cause. Its reversible setting is in USB disks.')}</li></ol>
    <button class="btn" data-act="nav" data-page="usb">${dt('Opciones USB / energía','USB / power options')}</button></div>`;
  html+=`<div class="card"><h2>${dt('Historial de conexiones','Connection history')}</h2><p class="small">${dt('Conserva hasta 60 observaciones y 40 pruebas. Las observaciones incompletas no significan desconexión.','Keeps up to 60 observations and 40 tests. Incomplete observations do not establish a disconnect.')}</p>
    ${(hist.observations||[]).slice(-12).reverse().map(o=>`<p class="small"><b>${esc(dockTime(o.time))}</b> · ${o.complete?'✓':'?'} ${esc((o.docks||[]).map(d=>`${d.bridge} ${d.speed||'?'} (${d.disks.length})`).join(' · ')||dt('sin docks visibles','no docks visible'))} ${o.mapping_changed?' · '+dt('nueva sesión / cambio','new session / change'):''}</p>`).join('')}</div>`;
  box.innerHTML=html;
}
async function dockScan(smart=true) {
  if(S.dock.busy) return;
  S.dock.busy=true;
  try { const r=await runJob(api('dock_scan',smart),$('#dockTask'),dt('Diagnosticando; las consultas que no responden tienen límite…','Diagnosing; unresponsive queries are time-limited…'));
    if(r) S.dock.res=r; S.dock.history=await api('dock_history');
  }catch(e){fail(e);}finally{S.dock.busy=false;renderDock();}
}
Object.assign(ACTIONS,{
 'dock-scan':()=>dockScan(true),
 'dock-monitor':()=>{if(S.dock.timer){clearInterval(S.dock.timer);S.dock.timer=null;}else{S.dock.timer=setInterval(()=>dockScan(false),30000);dockScan(false);}renderDock();},
 'dock-bench':async el=>{if(S.dock.busy)return;const di=+el.dataset.di,d=S.dock.res.docks[di],roots=$$(`[data-dockroot="${di}"]:checked`).map(x=>x.value),write=$('#dockMode'+di).value==='write',mb=+$('#dockMb'+di).value;
   if(!roots.length)return toast(dt('Selecciona discos.','Select drives.'),true);
   if(write && !await modal({title:dt('Prueba de escritura','Write test'),body:`<p>${dt('Se creará y verificará un archivo temporal en cada unidad seleccionada. Detén otras copias. No continúes si necesitas recuperar datos de estas unidades.','A temporary file will be created and verified on each selected drive. Stop other copies. Do not proceed if these drives need data recovery.')}</p><p>${esc(roots.join(', '))} · ${mb} MiB</p>`,ok:dt('Probar escritura','Test writes')}))return;
   S.dock.busy=true;try{await runJob(api('dock_benchmark',d.id,roots,mb,el.dataset.all==='1',write),$('#dockTask'),dt('Midiendo…','Measuring…'));S.dock.history=await api('dock_history');}catch(e){fail(e);}finally{S.dock.busy=false;renderDock();}},
 'dock-model':async el=>{try{const di=+el.dataset.di,r=await api('dock_model',S.dock.res.docks[di].id,$('#dockModel'+di).value);S.dock.res.models[S.dock.res.docks[di].id]=r.model;toast(r.status);}catch(e){fail(e);}},
 'dock-downloads':()=>api('dock_downloads').catch(fail),
 'dock-export':async()=>{try{const p=await api('dock_export');toast(p);}catch(e){fail(e);}}
});
PAGE_RENDERERS.push(renderDock);
BOOT_HOOKS.push(async()=>{
  if(S.info.dock_mode){document.body.classList.add('dock-only');$('.brand b').textContent='Dock Lab';go('dock');}
  S.dock.history=await api('dock_history');renderDock();
});
