"use strict";
/* USB disks & docks: connection diagnosis, live port finder, speed test, moving data onto them. */

Object.assign(I18N.es, { usb: {
  nav: "Discos USB", title: "Discos USB y docks",
  sub: "Revisa cómo está conectado de verdad cada dock o disco USB: la velocidad que negoció el puerto, los hubs por los que pasa, el modo del driver y los errores que Windows registró. Te dice qué lo frena y cómo arreglarlo, te ayuda a encontrar el mejor puerto, mide la velocidad de cada disco y te deja mover datos a ellos.",
  scan: "Revisar", scanning: "Revisando conexiones USB…", none: "No hay discos ni docks USB conectados.",
  finder: "Buscador de puerto", finder_on: "Buscando… mueve el cable a otro puerto", finder_off: "Detener",
  finder_d: "Mientras está activo se revisa cada 2 segundos. Cambia el cable del dock de puerto y mira el resultado aquí al instante.",
  ports: "Tu controlador tiene {n} puertos USB 3 ({free} libres).", sp_super: "USB 3 · 5 Gbps", sp_superplus: "USB 3 · 10 Gbps", sp_high: "USB 2 · 480 Mbps", sp_full: "USB 1 · 12 Mbps", sp_low: "USB 1 · 1.5 Mbps", sp_none: "velocidad desconocida",
  good: "¡Bien! Está en USB 3. Déjalo en este puerto.", bad: "Sigue en USB 2. Prueba otro puerto (azul, rojo o USB-C, atrás) y el cable USB 3 original.",
  gone: "No se detecta ningún dock: conéctalo en otro puerto.", path: "Ruta", direct: "directo al controlador",
  disks: "Discos", disk: "Disco", letter: "Unidad", model: "Modelo", free: "Libre", errors: "Ver Dock Lab", speed: "Velocidad (escritura / lectura)",
  test_one: "Probar uno por uno", test_all: "Probar todos a la vez", test_size: "Tamaño de prueba", testing: "Midiendo velocidad (se escribe y borra un archivo temporal)…",
  test_d: "Escribe y lee un archivo temporal sin usar la caché de Windows, así mide el disco y el cable reales. «Todos a la vez» muestra cuánto comparte el dock un solo cable.",
  test_total: "Todos a la vez: {w} MB/s escritura · {r} MB/s lectura en total.",
  suspend: "Suspensión selectiva USB activada", suspend_d: "Windows puede apagar el puerto del dock para ahorrar energía; con discos externos eso provoca desconexiones. Desactivarla no tiene efecto en un PC de escritorio más allá de un consumo mínimo.",
  suspend_btn: "Desactivar suspensión selectiva", suspend_t: "¿Desactivar la suspensión selectiva USB?", suspend_b: "Cambia una opción del plan de energía actual (con corriente y con batería). Se puede volver a activar en Opciones de energía.",
  suspend_done: "Suspensión selectiva desactivada.",
  migrate: "Mover datos a estos discos", migrate_d: "Copia una carpeta a un disco USB, verifica que la copia sea idéntica y solo entonces libera el espacio en el origen.",
  source: "Carpeta a mover", pick: "Elegir carpeta…", dest: "Disco destino", mode: "Modo",
  m_archive: "Archivar (recomendado para USB): la carpeta pasa al disco USB y deja de estar en el origen.",
  m_link: "Mover y dejar enlace: los programas siguen encontrándola en la ruta original, pero fallarán si el dock se desconecta.",
  migrate_btn: "Mover", migrate_t: "¿Mover {name} a {dest}?", unstable_warn: "Este dock está inestable o en USB 2 ahora mismo. Arregla la conexión antes de mover datos: una desconexión a mitad de la copia la cancela (tu original queda intacto, pero perderás tiempo).",
  moved: "Movida: {name} → {target} ({size}). El original sigue guardado: libéralo en «Mover a otro disco».", no_dest: "No hay discos USB con espacio.",
  f_unstable_now: "Inestable ahora mismo: {count} errores en los últimos 15 minutos (último a las {time}). Los discos se están desconectando y reconectando.",
  x_unstable_now: "No copies ni muevas datos ahora. Revisa el adaptador de corriente del dock, cambia a un puerto USB 3 directo y usa el cable original.",
  f_no_disks: "El dock está conectado pero Windows no ve ningún disco en este momento.",
  x_no_disks: "Revisa que el adaptador de corriente esté enchufado y encendido, y el cable bien puesto.",
  f_usb2_link: "Conectado como USB 2.0 (480 Mbps) aunque el dock soporta USB 3 (5 Gbps): hasta 10 veces más lento.",
  x_usb2_link: "Conéctalo a un puerto azul, rojo o USB-C de la parte de atrás de la PC, con el cable USB 3.0 del dock. Usa el «Buscador de puerto».",
  f_usb3_link: "Conectado a {speed}. Bien.", f_speed_unknown: "No se pudo leer la velocidad del puerto: el dock no terminó de conectarse (se está reiniciando, le falta corriente o el cable falla).",
  f_usb2_port: "Está en un puerto USB 2.0 de la tarjeta madre: los puertos negros que alimenta un hub interno.",
  x_usb2_port: "Esos puertos nunca llegan a USB 3. Muévelo a un puerto USB 3.",
  f_via_hub: "Pasa por {count} hub USB antes de llegar a la PC: comparte ancho de banda y corriente con otros dispositivos.",
  x_via_hub: "Para un dock de varios discos, conéctalo directo a la PC.",
  f_no_uasp: "Usa el modo BOT (driver USBSTOR), no UASP. Es algo más lento con varios discos a la vez; depende del chip del dock, no de Windows.",
  f_disk_errors: "{count} errores o reintentos de disco en los últimos 30 días (último: {time}).",
  x_disk_errors: "Casi siempre es la conexión (USB 2, hub, cable o corriente). Si siguen apareciendo con el dock en USB 3, revisa los discos.",
  f_disk_hotspot: "La unidad {letter} (disco {disk}) acumula {count} de esos errores.",
  x_disk_hotspot: "Si con buena conexión sigue fallando, ese disco puede estar dañado: copia lo importante y considera reemplazarlo.",
  f_shared_link: "{disks} discos comparten un solo cable USB: unos {mbs} MB/s por disco cuando trabajan a la vez." },
});
Object.assign(I18N.es, { dg: {
  off: "Desactivar este disco", off_short: "Desactivar", on: "Reactivar", forget: "Quitar de la lista",
  off_t: "¿Desactivar {name}?",
  off_b: "Windows dejará de usar solo este disco: no lo montará, no le pasará la comprobación de errores y no se congelará por él. Los demás discos del dock siguen funcionando. Windows lo recuerda aunque desconectes el dock o reinicies.",
  off_b2: "Tus archivos no se tocan. Para volver a usarlo, pulsa <b>Reactivar</b> aquí (en Inicio o en Discos USB). Windows te pedirá permiso de administrador.",
  looking: "Buscando el disco de {letter}…", working: "Esperando el permiso de Windows…",
  done: "{name} desactivado. Ya puedes conectar el dock sin que se congele.", done_on: "{name} reactivado.",
  reboot: "Windows aplicará el cambio cuando reinicies.",
  e_timeout: "La unidad {letter} no responde ni para identificarla. Abre Discos USB y desactívala desde la lista de discos, o desconecta el dock y vuelve a intentarlo.",
  e_not_found: "No se encontró el disco de la unidad {letter}.", e_system: "No se puede desactivar el disco donde está Windows.",
  e_cancelled: "Cancelaste el permiso de administrador. No se cambió nada.", e_failed: "Windows no pudo cambiar el disco (código {code}). Si está desconectado, conéctalo y vuelve a intentarlo.",
  list: "Discos desactivados", list_d: "SpaceSweep le pidió a Windows que no use estos discos. Conecta el dock para poder reactivarlos.",
  was: "antes {letter}", since: "desde {when}" },
});
Object.assign(I18N.en, { dg: {
  off: "Turn off this disk", off_short: "Turn off", on: "Turn back on", forget: "Remove from list",
  off_t: "Turn off {name}?",
  off_b: "Windows will stop using only this disk: it won't mount it, won't run Error Checking on it and won't freeze because of it. The other disks in the dock keep working. Windows remembers this even if you unplug the dock or restart.",
  off_b2: "Your files aren't touched. To use it again, press <b>Turn back on</b> here (on Home or USB disks). Windows will ask for administrator permission.",
  looking: "Finding the disk behind {letter}…", working: "Waiting for Windows permission…",
  done: "{name} turned off. You can plug in the dock without it freezing.", done_on: "{name} turned back on.",
  reboot: "Windows will apply the change when you restart.",
  e_timeout: "Drive {letter} doesn't even answer to be identified. Open USB disks and turn it off from the disk list, or unplug the dock and try again.",
  e_not_found: "The disk behind drive {letter} wasn't found.", e_system: "The disk Windows is installed on can't be turned off.",
  e_cancelled: "You cancelled the administrator prompt. Nothing changed.", e_failed: "Windows couldn't change the disk (code {code}). If it's unplugged, plug it in and try again.",
  list: "Turned-off disks", list_d: "SpaceSweep asked Windows not to use these disks. Plug in the dock to be able to turn them back on.",
  was: "was {letter}", since: "since {when}" },
});
Object.assign(I18N.en, { usb: {
  nav: "USB disks", title: "USB disks and docks",
  sub: "Checks how each USB dock or disk is really connected: the speed its port negotiated, the hubs in between, the driver mode and the errors Windows logged. It tells you what's slowing it down and how to fix it, helps you find the best port, measures each disk's speed and lets you move data onto them.",
  scan: "Check", scanning: "Checking USB connections…", none: "No USB disks or docks connected.",
  finder: "Port finder", finder_on: "Searching… move the cable to another port", finder_off: "Stop",
  finder_d: "While active it re-checks every 2 seconds. Move the dock's cable to another port and see the result here instantly.",
  ports: "Your controller has {n} USB 3 ports ({free} free).", sp_super: "USB 3 · 5 Gbps", sp_superplus: "USB 3 · 10 Gbps", sp_high: "USB 2 · 480 Mbps", sp_full: "USB 1 · 12 Mbps", sp_low: "USB 1 · 1.5 Mbps", sp_none: "unknown speed",
  good: "Good! It's on USB 3. Leave it in this port.", bad: "Still on USB 2. Try another port (blue, red or USB-C, at the back) and the original USB 3 cable.",
  gone: "No dock detected: plug it into another port.", path: "Path", direct: "straight to the controller",
  disks: "Disks", disk: "Disk", letter: "Drive", model: "Model", free: "Free", errors: "See Dock Lab", speed: "Speed (write / read)",
  test_one: "Test one by one", test_all: "Test all at once", test_size: "Test size", testing: "Measuring speed (a temporary file is written and deleted)…",
  test_d: "Writes and reads a temporary file bypassing the Windows cache, so it measures the real disk and cable. \"All at once\" shows how much the dock shares one cable.",
  test_total: "All at once: {w} MB/s write · {r} MB/s read in total.",
  suspend: "USB selective suspend is on", suspend_d: "Windows may power down the dock's port to save energy; with external disks that causes disconnects. Turning it off costs next to nothing on a desktop PC.",
  suspend_btn: "Turn off selective suspend", suspend_t: "Turn off USB selective suspend?", suspend_b: "Changes an option of the current power plan (plugged in and on battery). You can turn it back on in Power Options.",
  suspend_done: "Selective suspend turned off.",
  migrate: "Move data onto these disks", migrate_d: "Copies a folder to a USB disk, verifies the copy is identical, and only then frees the space at the source.",
  source: "Folder to move", pick: "Pick folder…", dest: "Target disk", mode: "Mode",
  m_archive: "Archive (recommended for USB): the folder moves to the USB disk and leaves the source.",
  m_link: "Move and leave a link: programs still find it at the original path, but fail if the dock disconnects.",
  migrate_btn: "Move", migrate_t: "Move {name} to {dest}?", unstable_warn: "This dock is unstable or on USB 2 right now. Fix the connection before moving data: a disconnect mid-copy cancels it (your original stays intact, but you lose time).",
  moved: "Moved: {name} → {target} ({size}). The original is still kept: free it in \"Move to another drive\".", no_dest: "No USB disks with free space.",
  f_unstable_now: "Unstable right now: {count} errors in the last 15 minutes (last at {time}). The disks keep disconnecting and reconnecting.",
  x_unstable_now: "Don't copy or move data now. Check the dock's power adapter, move it to a direct USB 3 port and use the original cable.",
  f_no_disks: "The dock is connected but Windows sees no disks right now.",
  x_no_disks: "Check that the power adapter is plugged in and switched on, and the cable is seated.",
  f_usb2_link: "Connected as USB 2.0 (480 Mbps) although the dock supports USB 3 (5 Gbps): up to 10 times slower.",
  x_usb2_link: "Plug it into a blue, red or USB-C port at the back of the PC, with the dock's USB 3.0 cable. Use the Port finder.",
  f_usb3_link: "Connected at {speed}. Good.", f_speed_unknown: "Couldn't read the port speed: the dock didn't finish connecting (it's resetting, under-powered or the cable is failing).",
  f_usb2_port: "It's on a motherboard USB 2.0 port: the black ports fed by an internal hub.",
  x_usb2_port: "Those ports never reach USB 3. Move it to a USB 3 port.",
  f_via_hub: "It goes through {count} USB hub before reaching the PC: bandwidth and power are shared with other devices.",
  x_via_hub: "For a multi-disk dock, plug it straight into the PC.",
  f_no_uasp: "Uses BOT mode (USBSTOR driver), not UASP. Somewhat slower with several disks at once; that's the dock's chip, not Windows.",
  f_disk_errors: "{count} disk errors or retries in the last 30 days (last: {time}).",
  x_disk_errors: "Almost always the connection (USB 2, hub, cable or power). If they keep appearing with the dock on USB 3, check the disks.",
  f_disk_hotspot: "Drive {letter} (disk {disk}) has {count} of those errors.",
  x_disk_hotspot: "If it keeps failing with a good connection, that disk may be failing: copy what matters and consider replacing it.",
  f_shared_link: "{disks} disks share a single USB cable: about {mbs} MB/s per disk when they work at once." },
});

I18N.es.home.f_usb = "Diagnostica docks y discos USB: puerto, velocidad, errores, y mueve datos a ellos.";
I18N.en.home.f_usb = "Diagnose USB docks and disks: port, speed, errors, and move data onto them.";

S.us = { res: null, live: null, timer: null, bench: {}, total: null, mb: "256", src: null, dest: null, mode: "archive" };

const spName = s => t("usb.sp_" + (s || "none"));
const spBadge = s => `<span class="badge ${s === "super" || s === "superplus" ? "b-safe" : s ? "b-danger" : "b-muted"}">${spName(s)}</span>`;
const LEVEL = { bad: ["b-danger", "alert"], warn: ["b-warn", "alert"], ok: ["b-safe", "check"], info: ["b-info", "infoc"] };
const hhmm = iso => iso ? new Date(iso).toLocaleString(S.lang === "es" ? "es-PR" : "en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }) : "—";

function finding(f) {
  const [cls, ic] = LEVEL[f.level] || LEVEL.info;
  const vars = { count: num(f.count), time: hhmm(f.last), speed: spName(f.speed), letter: f.letter ? f.letter + ":" : "?", disk: f.disk, disks: f.disks, mbs: f.per_disk_mbs ?? "?" };
  const fix = I18N[S.lang].usb["x_" + f.code];
  return `<div class="note ${f.level === "bad" || f.level === "warn" ? "warn" : ""}" style="margin:6px 0">${icon(ic)}<div><span class="badge ${cls}" style="margin-right:6px">${f.level === "ok" ? "OK" : "!"}</span>
    ${t("usb.f_" + f.code, vars)}${fix ? `<div class="small" style="margin-top:4px"><b>→</b> ${t("usb.x_" + f.code, vars)}</div>` : ""}</div></div>`;
}

function renderUsb() {
  const u = S.us;
  $("#page-usb").innerHTML = head(t("usb.title"), t("usb.sub")) +
    `<div class="card"><div class="row"><button class="btn primary" data-act="us-scan">${icon("disk")}${t("usb.scan")}</button>
      <button class="btn ${u.timer ? "danger" : ""}" data-act="us-finder">${icon("refresh")}${u.timer ? t("usb.finder_off") : t("usb.finder")}</button>
      <span class="grow"></span><span class="small muted">${u.res && u.res.ports ? t("usb.ports", { n: u.res.ports.usb3_ports, free: u.res.ports.usb3_free }) : ""}</span></div>
      <div id="usFinder">${finderHtml()}</div></div>
     <div class="task hidden" id="usTask"></div><div id="usBody"></div>`;
  renderUsbBody();
}

function finderHtml() {
  const u = S.us;
  if (!u.timer) return "";
  const devs = u.live || [];
  if (!devs.length) return `<div class="note warn" style="margin-top:12px">${icon("alert")}<div><b>${t("usb.gone")}</b><div class="small">${t("usb.finder_d")}</div></div></div>`;
  return devs.map(d => {
    const ok = d.speed === "super" || d.speed === "superplus";
    return `<div class="note ${ok ? "" : "warn"}" style="margin-top:12px;font-size:15px">${icon(ok ? "check" : "alert")}<div class="grow">
      <b>${esc(d.bridge)} ${esc(d.vid)}:${esc(d.pid)}</b> ${spBadge(d.speed)}
      <div style="margin-top:4px">${ok ? t("usb.good") : t("usb.bad")}</div><div class="small muted">${t("usb.finder_d")}</div></div></div>`;
  }).join("");
}

function renderUsbBody() {
  const u = S.us, el = $("#usBody");
  if (!el) return;
  if (!u.res) { el.innerHTML = `<div class="card">${empty(t("usb.sub"), "disk")}</div>`; return; }
  const r = u.res;
  let html = `<div class="card"><h2>Dock Lab</h2><p>${S.lang === "es" ? "Los errores históricos del sistema no se asignan a discos actuales: el número puede cambiar al reconectar. Usa Dock Lab para SMART, historial y pruebas acotadas." : "Historical system errors are not assigned to current disks: disk numbers can change after reconnecting. Use Dock Lab for SMART, history and bounded tests."}</p><button class="btn primary" data-act="nav" data-page="dock">Dock Lab →</button></div>` + offListCard();
  if (r.suspend && (r.suspend.ac || r.suspend.dc)) {
    html += `<div class="card"><div class="row"><h2 class="grow">${icon("alert")}${t("usb.suspend")}</h2>
      <button class="btn" data-act="us-suspend">${t("usb.suspend_btn")}</button></div><p class="lead">${t("usb.suspend_d")}</p></div>`;
  }
  if (!r.docks.length) html += `<div class="card">${empty(t("usb.none"), "disk")}</div>`;
  for (const d of r.docks) {
    const path = d.path.length ? d.path.map(p => `${esc(p.name || "?")}${p.vidpid ? ` <span class="muted">(${esc(p.vidpid)})</span>` : ""}`).join(" → ") : t("usb.direct");
    html += `<div class="card"><div class="row"><h2 class="grow">${icon("disk")}${esc(d.bridge)} <span class="muted small mono">${esc(d.vid)}:${esc(d.pid)}</span></h2>
      ${spBadge(d.speed)}<span class="badge ${d.uasp ? "b-safe" : "b-muted"}">${d.uasp ? "UASP" : "BOT (USBSTOR)"}</span></div>
      <p class="small muted">${t("usb.path")}: ${path} → <b>${esc(d.bridge)}</b></p>
      ${d.findings.map(finding).join("")}`;
    if (d.disks.length) {
      html += `<h3 style="margin:16px 0 6px">${t("usb.disks")}</h3><div class="tbl-wrap"><table><thead><tr><th>${t("usb.disk")}</th><th>${t("usb.letter")}</th>
        <th>${t("usb.model")}</th><th class="num">${t("common.size")}</th><th class="num">${t("usb.free")}</th><th class="num">${t("usb.errors")}</th><th>${t("usb.speed")}</th><th></th></tr></thead><tbody>
        ${d.disks.map(k => { const v = k.volumes[0] || {}; const ev = k.events || {}; const errs = (ev.errors || 0) + (ev.retries || 0) + (ev.removed || 0);
          const b = v.letter ? u.bench[v.letter + ":\\"] : null;
          return `<tr><td>${k.number}</td><td><b>${esc(k.volumes.map(x => x.letter + ":").join(" ") || "—")}</b> <span class="small muted">${esc(v.label || "")}</span></td>
          <td class="small">${esc(k.model)}</td><td class="num">${size(k.size)}</td><td class="num">${v.free != null ? size(v.free) : "—"}</td>
          <td class="num">${errs ? `<span class="badge ${errs >= 10 ? "b-danger" : "b-warn"}">${num(errs)}</span>` : "0"}</td>
          <td class="small">${b ? (b.error ? `<span class="muted">${esc(b.error)}</span>` : `<b>${b.write_mbs}</b> / <b>${b.read_mbs}</b> MB/s`) : "—"}</td>
          <td>${k.instance ? `<button class="btn sm ${errs >= 10 ? "danger" : ""}" data-act="dg-off" data-instance="${esc(k.instance)}" data-letter="${esc(v.letter || "")}"
            data-label="${esc(v.label || "")}" data-name="${esc(k.model || "")}" data-size="${k.size || 0}" data-number="${k.number}">${t("dg.off_short")}</button>` : ""}</td></tr>`; }).join("")}
        </tbody></table></div>
        <div class="row" style="margin-top:10px"><label class="muted small">${t("usb.test_size")}</label><select id="usMb">${["64", "256", "1024"].map(m => `<option value="${m}" ${u.mb === m ? "selected" : ""}>${m} MB</option>`).join("")}</select>
          <button class="btn sm" data-act="us-bench" data-dock="${esc(d.id)}" data-together="0">${t("usb.test_one")}</button>
          <button class="btn sm" data-act="us-bench" data-dock="${esc(d.id)}" data-together="1">${t("usb.test_all")}</button>
          <span class="small muted grow">${t("usb.test_d")}</span></div>
        ${u.total && u.total.dock === d.id ? `<p class="small"><b>${t("usb.test_total", { w: u.total.total_write ?? "—", r: u.total.total_read ?? "—" })}</b></p>` : ""}`;
    }
    html += `</div>`;
  }
  const dests = r.docks.flatMap(d => d.disks.flatMap(k => k.volumes.filter(v => v.letter && v.free).map(v => ({ ...v, dock: d }))));
  if (dests.length) {
    if (!u.dest || !dests.some(v => v.letter === u.dest)) u.dest = dests.reduce((a, b) => (b.free > a.free ? b : a)).letter;
    html += `<div class="card"><h2>${icon("disk")}${t("usb.migrate")}</h2><p class="lead">${t("usb.migrate_d")}</p>
      <div class="row"><label class="muted">${t("usb.source")}</label><span class="mono grow">${u.src ? esc(pp(u.src)) : "—"}</span>
        <button class="btn sm" data-act="us-src">${icon("folder")}${t("usb.pick")}</button></div>
      <div class="row" style="margin-top:10px"><label class="muted">${t("usb.dest")}</label><select id="usDest">${dests.map(v =>
        `<option value="${esc(v.letter)}" ${v.letter === u.dest ? "selected" : ""}>${esc(v.letter)}: ${esc(v.label || "")} — ${size(v.free)} ${t("common.free")}</option>`).join("")}</select></div>
      <div style="display:grid;gap:6px;margin-top:10px">
        <label class="row small"><input type="radio" name="usMode" value="archive" ${u.mode === "archive" ? "checked" : ""}> ${t("usb.m_archive")}</label>
        <label class="row small"><input type="radio" name="usMode" value="link" ${u.mode === "link" ? "checked" : ""}> ${t("usb.m_link")}</label></div>
      <div class="row" style="margin-top:12px"><span class="grow"></span><button class="btn primary" data-act="us-move" ${u.src ? "" : "disabled"}>${t("usb.migrate_btn")}</button></div></div>`;
  }
  el.innerHTML = html;
}

async function usbScan() {
  if (!$("#usTask")) renderUsb();
  try {
    const res = await runJob(api("usb_scan"), $("#usTask"), t("usb.scanning"));
    if (res) { S.us.res = res; renderUsb(); }
  } catch (e) { fail(e); }
}

async function finderTick() {
  try { S.us.live = await api("usb_live"); } catch (e) { S.us.live = []; }
  const box = $("#usFinder");
  if (box) box.innerHTML = finderHtml();
}

/* ---------------------------------------------------------------- turning one problem disk off (diskguard.py) */
const dgName = d => d.name || (d.letter ? d.letter + ":" : "?");
function offListCard() {
  const off = S.off || [];
  if (!off.length) return "";
  return `<div class="card"><h2>${icon("alert")}${t("dg.list")}</h2><p class="lead small">${t("dg.list_d")}</p>
    <div class="task hidden dg-task"></div>
    ${off.map(d => `<div class="row" style="margin-top:8px"><div class="grow"><b>${esc(dgName(d))}</b>
      <span class="small muted">${d.letter ? t("dg.was", { letter: d.letter + ":" }) : ""}${d.label ? " · " + esc(d.label) : ""}${d.size ? " · " + size(d.size) : ""} · ${t("dg.since", { when: hhmm(d.when) })}</span></div>
      <button class="btn sm primary" data-act="dg-on" data-instance="${esc(d.instance)}">${t("dg.on")}</button>
      <button class="btn sm" data-act="dg-forget" data-instance="${esc(d.instance)}">${t("dg.forget")}</button></div>`).join("")}</div>`;
}
async function loadOff() {
  try { S.off = await api("disks_disabled"); } catch (e) { S.off = []; }
}
function dgRefresh() {
  loadDrives();
  if (S.us.res) renderUsbBody();
}
function dgBox() {
  const page = $("#page-" + S.page);
  return (page && page.querySelector(".dg-task")) || (S.page === "usb" && $("#usTask")) || $("#repTask");
}
async function dgDisable(disk) {
  const name = dgName(disk);
  const ok = await modal({ title: t("dg.off_t", { name }), body: `<p>${t("dg.off_b")}</p><p class="small muted">${t("dg.off_b2")}</p>`,
    ok: t("dg.off"), okClass: "danger" });
  if (!ok) return;
  try {
    const res = await runJob(api("disk_disable", disk.instance, disk), dgBox(), t("dg.working"));
    if (!res) return;
    if (!res.ok) { toast(t("dg.e_" + res.error, { code: res.code }), true); return; }
    toast(t("dg.done", { name: dgName(disk) }) + (res.reboot ? " " + t("dg.reboot") : ""));
    await loadOff();
    dgRefresh();
  } catch (e) { fail(e); }
}
BOOT_HOOKS.push(() => loadOff().then(() => { renderHome(); renderUsbBody(); }));
PAGE_RENDERERS.push(renderUsb);
PAGE_ENTER.usb = () => { if (!S.us.res) usbScan(); };
Object.assign(ACTIONS, {
  "us-scan": () => usbScan(),
  "us-finder": () => {
    const u = S.us;
    if (u.timer) { clearInterval(u.timer); u.timer = null; renderUsb(); usbScan(); return; }
    u.timer = setInterval(finderTick, 2000);
    renderUsb();
    finderTick();
  },
  "us-suspend": async () => {
    const ok = await modal({ title: t("usb.suspend_t"), body: `<p>${t("usb.suspend_b")}</p>`, ok: t("usb.suspend_btn") });
    if (!ok) return;
    try { await api("usb_disable_suspend"); toast(t("usb.suspend_done")); usbScan(); } catch (e) { fail(e); }
  },
  "us-bench": () => go("dock"),
  "dg-off": async el => {
    const ds = el.dataset;
    if (ds.instance) return dgDisable({ instance: ds.instance, letter: ds.letter, label: ds.label, name: ds.name, size: +ds.size || 0, number: +ds.number });
    toast(t("dg.looking", { letter: ds.letter + ":" }));
    try {
      const d = await api("disk_lookup", ds.letter);
      if (d.error) { toast(t("dg.e_" + d.error, { letter: ds.letter + ":" }), true); return; }
      const known = (S.stuck || []).concat(S.drives || []).find(x => x.letter === ds.letter) || {};
      dgDisable({ ...d, label: known.label || "", size: known.total || 0 });
    } catch (e) { fail(e); }
  },
  "dg-on": async el => {
    const d = (S.off || []).find(x => x.instance === el.dataset.instance) || { instance: el.dataset.instance };
    try {
      const res = await runJob(api("disk_enable", d.instance), dgBox(), t("dg.working"));
      if (!res) return;
      if (!res.ok) { toast(t("dg.e_" + res.error, { code: res.code }), true); return; }
      toast(t("dg.done_on", { name: dgName(d) }) + (res.reboot ? " " + t("dg.reboot") : ""));
      await loadOff();
      dgRefresh();
    } catch (e) { fail(e); }
  },
  "dg-forget": async el => {
    try { S.off = await api("disk_forget", el.dataset.instance); dgRefresh(); } catch (e) { fail(e); }
  },
  "us-src": async () => { const p = await pickFolder(); if (p) { S.us.src = p; renderUsbBody(); } },
  "us-move": async () => {
    const u = S.us;
    const dock = u.res.docks.find(d => d.disks.some(k => k.volumes.some(v => v.letter === u.dest)));
    const risky = dock && dock.findings.some(f => ["unstable_now", "usb2_link", "no_disks"].includes(f.code));
    const ok = await modal({ title: t("usb.migrate_t", { name: base(u.src), dest: u.dest + ":" }),
      body: `<p>${t(u.mode === "archive" ? "usb.m_archive" : "usb.m_link")}</p>${risky ? `<div class="note warn">${icon("alert")}<div>${t("usb.unstable_warn")}</div></div>` : ""}`,
      ok: t("usb.migrate_btn"), okClass: risky ? "danger" : "primary" });
    if (!ok) return;
    try {
      const res = await runJob(api("move_run", u.src, u.dest + ":\\SpaceSweep", u.mode === "link"), $("#usTask"), t("mv.moving"));
      if (!res) return;
      toast(t("usb.moved", { name: base(u.src), target: res.target, size: size(res.size) }));
      u.src = null;
      loadDrives();
      usbScan();
    } catch (e) { fail(e); }
  },
});
CHANGE_HOOKS.push(el => {
  if (el.id === "usDest") S.us.dest = el.value;
  if (el.name === "usMode") S.us.mode = el.value;
  if (el.id === "usMb") S.us.mb = el.value;
});
