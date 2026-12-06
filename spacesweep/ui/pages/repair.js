"use strict";
// Repair disks: why Windows keeps asking to "scan and fix" a drive, and a one-click chkdsk /f for it.
S.rep = {res: null, last: null, busy: false, open: false};
const repResult = r => ({clean: dt("No encontró errores", "No errors found"), fixed: dt("Encontró errores y los corrigió", "Found errors and fixed them"),
  cleaned: dt("Hizo una limpieza menor", "Did minor cleanup"), failed: dt("No pudo terminar la reparación", "Could not finish the repair")}[r] || r);

function repNote(n) {
  const text = {
    dirty: dt("Windows lo tiene marcado para reparar: por eso te pregunta «Examinar y reparar». La marca se quita con Reparar.",
      "Windows has it flagged for repair: that's why it keeps asking to “Scan and fix”. Repair clears the flag."),
    corruption: dt(`NTFS encontró daños en el sistema de archivos ${n.n} veces.`, `NTFS found file system damage ${n.n} times.`),
    reconnects: dt(`Se desconectó y volvió a conectar unas ${n.n} veces en 7 días. Si se cae mientras escribe, Windows lo vuelve a marcar.`,
      `It disconnected and came back about ${n.n} times in 7 days. If it drops during a write, Windows flags it again.`),
    requests: [n.n ? dt(`Windows pidió revisarlo ${n.n} veces.`, `Windows asked to check it ${n.n} times.`) : "",
      n.lost ? dt(`${n.lost} escrituras no se pudieron guardar al desconectarse.`, `${n.lost} writes could not be saved when it dropped.`) : ""].filter(Boolean).join(" "),
    retries: dt(`${n.n} errores o reintentos de lectura y escritura en 7 días.`, `${n.n} read/write errors or retries in 7 days.`),
    hub: dt(`Está conectado a través de un hub (${n.hub}). Conéctalo directo a un puerto USB 3 de la PC: un hub suele quedarse corto de corriente para un disco.`,
      `It goes through a hub (${n.hub}). Plug it straight into a USB 3 port on the PC: hubs often can't power a disk.`)
  }[n.key];
  return `<div class="note ${n.level === "bad" ? "" : "warn"}"><div>${esc(text || n.key)}</div></div>`;
}

function renderRepair() {
  const box = $("#repairPanel"); if (!box) return;
  if (S.rep.busy && $("#repTask") && !$("#repTask").classList.contains("hidden")) return;
  const r = S.rep.res, need = r ? r.volumes.filter(v => v.status !== "ok") : [];
  let html = `<div class="card"><div class="row"><h2 class="grow">${dt("Reparar discos", "Repair disks")}</h2>
      ${r ? `<span class="badge ${need.some(v => v.dirty) ? "b-danger" : need.length ? "b-warn" : "b-safe"}">${need.some(v => v.dirty)
        ? dt("Hay discos por reparar", "Disks need repair") : need.length ? dt("Revisar", "Review") : dt("Todo en orden", "All good")}</span>` : ""}
      <button class="btn" data-act="rep-scan" ${S.rep.busy ? "disabled" : ""}>${r ? dt("Volver a revisar", "Check again") : dt("Revisar discos", "Check disks")}</button></div>
    <p>${dt("Windows pregunta «¿Examinar y reparar?» cuando un disco quedó marcado como dañado, casi siempre porque se desconectó mientras escribía. Reparar corre chkdsk /f una vez y quita la marca; si el disco se sigue cayendo, la marca vuelve. Por eso aquí también ves cuántas veces se desconectó y por qué.",
      "Windows asks “Scan and fix?” when a disk was flagged as damaged, almost always because it dropped off during a write. Repair runs chkdsk /f once and clears the flag; if the disk keeps dropping, the flag comes back. That's why this also shows how often it disconnected and why.")}</p>
    <div id="repTask" class="task hidden"></div>`;
  if (r) {
    if (!need.length) html += `<p class="small muted">${dt("Ningún disco tiene la marca de reparación ni errores recientes.", "No disk has the repair flag or recent errors.")}</p>`;
    need.forEach(v => {
      html += `<div class="card"><div class="row"><h2 class="grow">${esc(v.letter)}: ${esc(v.label || "")} <span class="small muted">${esc(v.model || "")} · ${esc(v.fs || "")} · ${size(v.size || 0)}</span></h2>
        <span class="badge ${v.dirty ? "b-danger" : "b-warn"}">${v.dirty ? dt("Marcado para reparar", "Flagged for repair") : dt("Inestable", "Unstable")}</span>
        ${v.can_repair && v.dirty ? `<button class="btn primary" data-act="rep-run" data-letter="${esc(v.letter)}" ${S.rep.busy ? "disabled" : ""}>${dt("Reparar", "Repair")}</button>` : ""}
        ${v.can_repair && !v.dirty ? `<button class="btn" data-act="rep-run" data-letter="${esc(v.letter)}" ${S.rep.busy ? "disabled" : ""}>${dt("Revisar con chkdsk", "Check with chkdsk")}</button>` : ""}</div>
        ${v.notes.map(repNote).join("")}
        ${v.system ? `<p class="small muted">${dt("La unidad del sistema solo se repara al reiniciar Windows.", "The system drive can only be repaired when Windows restarts.")}</p>` : ""}</div>`;
    });
    if (need.some(v => v.notes.some(n => n.key === "reconnects" || n.key === "retries")))
      html += `<p class="small muted">${dt("Para que no vuelva a pasar: expulsa antes de desconectar; usa un puerto USB 3 directo y no un hub; en el dock, prueba otra bahía o la fuente. El aviso de la bandeja te dirá si un disco se vuelve a marcar.",
        "To stop it happening again: eject before unplugging; use a direct USB 3 port, not a hub; in the dock, try another bay or the power supply. The tray will tell you if a disk gets flagged again.")}</p>`;
  }
  const l = S.rep.last;
  if (l) html += `<div class="note ${l.result === "failed" || l.dirty_after ? "warn" : ""}"><div><b>${esc(l.letter)}: ${esc(repResult(l.result))}</b> · ${fcTime(l.seconds)}
      · ${l.dirty_after === false ? dt("ya no está marcado: Windows dejará de preguntar", "no longer flagged: Windows will stop asking")
        : l.dirty_after ? dt("sigue marcado; puede que el disco se haya desconectado durante la reparación", "still flagged; the disk may have dropped during the repair") : ""}
      <details><summary>${dt("Salida de chkdsk", "chkdsk output")}</summary><pre class="small">${esc((l.output || []).join("\n"))}</pre></details></div></div>`;
  if (r?.history?.length) html += `<details><summary>${dt("Reparaciones anteriores", "Previous repairs")}</summary>${r.history.slice().reverse().map(h =>
    `<p class="small">${esc(dockTime(h.time))} · ${esc(h.letter)}: · ${esc(repResult(h.result))}${h.dirty_after === false ? " · " + dt("marca quitada", "flag cleared") : ""}</p>`).join("")}</details>`;
  box.innerHTML = html + "</div>";
}

async function repScan() {
  if (S.rep.busy) return;
  S.rep.busy = true; renderRepair();
  try { const r = await runJob(api("repair_scan"), $("#repTask"), dt("Revisando discos y el registro de Windows…", "Checking disks and the Windows log…")); if (r) S.rep.res = r; }
  catch (e) { fail(e); } finally { S.rep.busy = false; renderRepair(); }
}

Object.assign(ACTIONS, {
  "rep-scan": repScan,
  "rep-run": async el => {
    if (S.rep.busy) return;
    const L = el.dataset.letter, v = S.rep.res?.volumes.find(x => x.letter === L) || {};
    if (!await modal({title: dt(`Reparar ${L}:`, `Repair ${L}:`), ok: dt("Reparar", "Repair"), body:
      `<p>${dt(`Se correrá <b>chkdsk ${L}: /f /x</b>. Windows te pedirá permiso de administrador.`, `This runs <b>chkdsk ${L}: /f /x</b>. Windows will ask for administrator permission.`)}</p>
       <ul><li>${dt(`Se cierran los archivos abiertos en ${L}: mientras dura. Guarda y cierra lo que tengas abierto de ese disco.`, `Open files on ${L}: are closed while it runs. Save and close anything open from that disk.`)}</li>
       <li>${dt("Tarda de un par de minutos a más de una hora en discos grandes o muy llenos. No desconectes el disco.", "It takes from a couple of minutes to over an hour on large or full disks. Don't unplug the disk.")}</li>
       ${v.notes?.some(n => n.key === "reconnects") ? `<li><b>${dt("Este disco se está desconectando. Si tiene datos que no tienes en otro lugar, cópialos primero y conéctalo directo a la PC antes de reparar.", "This disk keeps disconnecting. If it holds data you have nowhere else, copy it first and plug it straight into the PC before repairing.")}</b></li>` : ""}</ul>`})) return;
    S.rep.busy = true; renderRepair();
    try {
      const r = await runJob(api("repair_run", L), $("#repTask"), dt(`Reparando ${L}:. No desconectes el disco…`, `Repairing ${L}:. Don't unplug the disk…`));
      if (r) { S.rep.last = r; toast(`${L}: ${repResult(r.result)}`, r.result === "failed"); }
    } catch (e) { fail(e); } finally { S.rep.busy = false; }
    await repScan();
  }
});
PAGE_RENDERERS.push(renderRepair);
