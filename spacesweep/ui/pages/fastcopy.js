"use strict";
// Fast copy to a dock disk: one copy at a time, live speed against what the disk measured in Dock Lab.
S.fc = {sources: [], dest: "", workers: 4, pack: false, plan: null, last: null, history: [], busy: false};
const fcTime = s => s == null ? "—" : s >= 3600 ? `${Math.floor(s/3600)} h ${Math.round(s%3600/60)} min` : s >= 60 ? `${Math.floor(s/60)} min ${Math.round(s%60)} s` : `${Math.round(s)} s`;
const fcPhase = p => ({plan: dt("Analizando archivos…", "Scanning files…"), big: dt("Archivos grandes, uno a la vez y sin caché", "Big files, one at a time, uncached"),
  small: dt("Archivos pequeños, varios a la vez", "Small files, several at once"), pack: dt("Empaquetando archivos pequeños en .zip", "Packing small files into .zip")}[p] || "");

function fcEstimate(p) {
  // Big files run at the disk's measured write speed; small files are bound by per-file work (measured ~15-20 MB/s with 4 workers, ~40 MB/s packed).
  const ref = p.measured_write || 90, small = S.fc.pack ? 40 : S.fc.workers >= 4 ? 18 : S.fc.workers >= 2 ? 10 : 8;
  return p.big_bytes / 1e6 / ref + p.small_bytes / 1e6 / Math.min(ref, small) + p.small_files * (S.fc.pack ? 0.0004 : 0.002 / S.fc.workers);
}

function renderFastcopy() {
  const box = $("#fastcopyPanel"); if (!box) return;
  if (S.fc.busy && $("#fcTask") && !$("#fcTask").classList.contains("hidden")) return;
  const p = S.fc.plan, r = S.fc.last;
  let html = `<div class="card"><h2>${dt("Copia rápida al dock", "Fast copy to the dock")}</h2>
    <p>${dt("Copia a un disco del dock a la vez, con el motor de copia de Windows: los archivos grandes uno tras otro y sin caché, los pequeños con varios hilos o empaquetados en un .zip. Nunca sobrescribe ni borra: si un archivo ya está igual se salta, y si la copia se corta, repetirla continúa donde quedó.",
      "Copies to one dock disk at a time with Windows' copy engine: big files one after another without the cache, small files with several threads or packed into one .zip. It never overwrites or deletes: identical files are skipped, and running an interrupted copy again resumes it.")}</p>
    <p class="small muted">${dt("Límite real: un disco de 2.5\" escribe unos 65–115 MB/s y las bahías del DS-4SSD comparten un canal, así que copiar a dos discos a la vez no suma. Los archivos grandes ya van al máximo del disco; lo que se gana es en archivos pequeños (≈2× con 4 hilos, ≈5× empaquetados).",
      "Real limit: a 2.5\" disk writes about 65–115 MB/s and the DS-4SSD bays share one channel, so copying to two disks at once does not add up. Big files already run at the disk's maximum; the gain is on small files (≈2× with 4 threads, ≈5× packed).")}</p>
    <div class="row"><b>${dt("Origen", "Source")}</b><span class="grow"></span>
      <button class="btn sm" data-act="fc-add-folder" ${S.fc.busy ? "disabled" : ""}>${dt("Añadir carpeta", "Add folder")}</button>
      ${S.info.native ? `<button class="btn sm" data-act="fc-add-files" ${S.fc.busy ? "disabled" : ""}>${dt("Añadir archivos", "Add files")}</button>` : ""}
      <button class="btn sm" data-act="fc-clear" ${S.fc.busy || !S.fc.sources.length ? "disabled" : ""}>${dt("Vaciar", "Clear")}</button></div>
    ${S.fc.sources.length ? `<ul class="small">${S.fc.sources.map(s => `<li>${esc(s)}</li>`).join("")}</ul>` : `<p class="small muted">${dt("Nada elegido todavía.", "Nothing picked yet.")}</p>`}
    <div class="row"><b>${dt("Destino", "Destination")}</b> <span class="grow">${S.fc.dest ? esc(S.fc.dest) : `<span class="muted">${dt("elige una carpeta en un disco del dock", "pick a folder on a dock disk")}</span>`}</span>
      <button class="btn sm" data-act="fc-dest" ${S.fc.busy ? "disabled" : ""}>${dt("Elegir destino", "Choose destination")}</button></div>
    <div class="row"><label>${dt("Hilos para archivos pequeños", "Threads for small files")} <select id="fcWorkers" ${S.fc.busy ? "disabled" : ""}>${[1, 2, 4, 8].map(n => `<option ${n === S.fc.workers ? "selected" : ""}>${n}</option>`).join("")}</select></label>
      <label><input type="checkbox" id="fcPack" ${S.fc.pack ? "checked" : ""} ${S.fc.busy ? "disabled" : ""}> ${dt("Empaquetar archivos pequeños (< 8 MB) en un .zip sin compresión", "Pack small files (< 8 MB) into one uncompressed .zip")}</label></div>
    <div class="row"><button class="btn" data-act="fc-plan" ${S.fc.busy || !S.fc.sources.length || !S.fc.dest ? "disabled" : ""}>${dt("Analizar", "Analyze")}</button>
      <button class="btn primary" data-act="fc-run" ${S.fc.busy || !p || !p.files || !p.fits ? "disabled" : ""}>${dt("Copiar", "Copy")}</button></div>
    <div id="fcTask" class="task hidden"></div>`;
  if (p) {
    html += `<div class="tbl-wrap"><table><tbody>
      <tr><td>${dt("Para copiar", "To copy")}</td><td><b>${num(p.files)}</b> ${dt("archivos", "files")} · <b>${size(p.bytes)}</b></td></tr>
      <tr><td>${dt("Grandes (≥ 8 MB) / pequeños", "Big (≥ 8 MB) / small")}</td><td>${num(p.big_files)} · ${size(p.big_bytes)} / ${num(p.small_files)} · ${size(p.small_bytes)}</td></tr>
      <tr><td>${dt("Ya están iguales (se saltan)", "Already identical (skipped)")}</td><td>${num(p.skipped)} · ${size(p.skipped_bytes)}</td></tr>
      <tr><td>${dt("Mismo nombre, distinto archivo (no se tocan)", "Same name, different file (left alone)")}</td><td>${num(p.conflicts)}</td></tr>
      <tr><td>${dt("Libre en destino", "Free on destination")}</td><td>${size(p.free)} ${p.fits ? "" : `<span class="badge b-danger">${dt("no cabe", "does not fit")}</span>`}</td></tr>
      <tr><td>${dt("Escritura medida de este disco", "Measured write speed of this disk")}</td><td>${p.measured_write ? p.measured_write + " MB/s" : dt("sin medir: haz una prueba de escritura abajo", "not measured: run a write test below")}</td></tr>
      <tr><td>${dt("Tiempo estimado", "Estimated time")}</td><td>≈ ${fcTime(fcEstimate(p))}</td></tr></tbody></table></div>
      ${p.small_files > 2000 && !S.fc.pack ? `<p class="note warn">${dt("Muchos archivos pequeños: es lo que más frena un disco mecánico. Empaquetarlos en .zip lo hace unas 5 veces más rápido (luego se abren con doble clic).", "Many small files: that is what slows a hard disk most. Packing them into a .zip is about 5 times faster (open it later with a double-click).")}</p>` : ""}
      ${p.conflict_examples.length ? `<details><summary>${dt("Ver conflictos", "View conflicts")}</summary>${p.conflict_examples.map(c => `<p class="small">${esc(c)}</p>`).join("")}</details>` : ""}`;
  }
  if (r) {
    const pct = r.ref && r.avg ? Math.min(100, Math.round(r.avg / r.ref * 100)) : null;
    html += `<div class="note ${r.error_count || r.cancelled ? "warn" : ""}"><div><b>${r.cancelled ? dt("Copia cancelada", "Copy cancelled") : dt("Copia terminada", "Copy finished")}</b>:
      ${num(r.files)} / ${num(r.files_planned)} ${dt("archivos", "files")} · ${size(r.bytes)} ${dt("en", "in")} ${fcTime(r.seconds)} · ${dt("media", "average")} ${r.avg ?? "—"} MB/s · ${dt("pico", "peak")} ${r.peak || "—"} MB/s
      ${pct != null ? ` · ${pct}% ${dt("de lo medido para el disco", "of the disk's measured speed")}` : ""}
      ${r.skipped ? `<div class="small">${num(r.skipped)} ${dt("ya estaban iguales y se saltaron.", "were already identical and skipped.")}</div>` : ""}
      ${r.conflicts ? `<div class="small">${num(r.conflicts)} ${dt("con el mismo nombre pero distintos no se tocaron.", "with the same name but different were left alone.")}</div>` : ""}
      ${r.zips?.length ? `<div class="small">${dt("Paquetes", "Packages")}: ${r.zips.map(esc).join(", ")}</div>` : ""}
      ${r.cancelled ? `<div class="small">${dt("Lo copiado se conserva. Vuelve a copiar para continuar.", "What was copied is kept. Copy again to resume.")}</div>` : ""}
      ${r.error_count ? `<details><summary>${num(r.error_count)} ${dt("errores", "errors")}</summary>${r.errors.map(e => `<p class="small">${esc(e)}</p>`).join("")}</details>` : ""}</div></div>`;
  }
  if (S.fc.history.length) html += `<details><summary>${dt("Copias anteriores", "Previous copies")}</summary>${S.fc.history.slice(-8).reverse().map(h =>
    `<p class="small">${esc(dockTime(h.time))} → ${esc(h.dest)} · ${num(h.files)} ${dt("archivos", "files")} · ${size(h.bytes)} · ${h.avg ?? "—"} MB/s${h.cancelled ? " · " + dt("cancelada", "cancelled") : ""}${h.error_count ? ` · ${h.error_count} ${dt("errores", "errors")}` : ""}</p>`).join("")}</details>`;
  box.innerHTML = html + "</div>";
}

function fcLabel(s) {
  let m; try { m = JSON.parse(s.message || "{}"); } catch { m = {}; }
  if (!m.total) return fcPhase(m.phase) || dt("Preparando…", "Preparing…");
  const ref = m.ref ? ` · ${Math.min(100, Math.round(m.rate / m.ref * 100))}% ${dt("del máximo medido", "of measured max")}` : "";
  return `${fcPhase(m.phase)} · ${m.rate} MB/s${ref} · ${dt("media", "avg")} ${m.avg} · ${size(m.done)} / ${size(m.total)} · ${dt("quedan", "left")} ${fcTime(m.eta)}`;
}

function fcRead() {
  const w = $("#fcWorkers"), p = $("#fcPack");
  if (w) S.fc.workers = +w.value;
  if (p) S.fc.pack = p.checked;
}

async function fcJob(start, label) {
  S.fc.busy = true; renderFastcopy();
  try { return await runJob(start, $("#fcTask"), label); }
  finally { S.fc.busy = false; }
}

Object.assign(ACTIONS, {
  "fc-add-folder": async () => { const p = await pickFolder(); if (p && !S.fc.sources.includes(p)) { S.fc.sources.push(p); S.fc.plan = null; } renderFastcopy(); },
  "fc-add-files": async () => { try { const list = await api("pick_files"); list.forEach(p => { if (!S.fc.sources.includes(p)) S.fc.sources.push(p); }); if (list.length) S.fc.plan = null; renderFastcopy(); } catch (e) { fail(e); } },
  "fc-clear": () => { S.fc.sources = []; S.fc.plan = null; renderFastcopy(); },
  "fc-dest": async () => { const p = await pickFolder(S.fc.dest); if (p) { S.fc.dest = p; S.fc.plan = null; } renderFastcopy(); },
  "fc-plan": async () => { fcRead(); try { S.fc.plan = await fcJob(api("fastcopy_plan", S.fc.sources, S.fc.dest), dt("Analizando archivos…", "Scanning files…")); S.fc.last = null; } catch (e) { fail(e); } renderFastcopy(); },
  "fc-run": async () => {
    fcRead();
    try {
      if (S.transfer?.data?.running) throw Error(dt("Detén la observación de copia antes de copiar.", "Stop the copy observer before copying."));
      const r = await fcJob(api("fastcopy_run", S.fc.sources, S.fc.dest, S.fc.workers, S.fc.pack), fcLabel);
      S.fc.history = (await api("fastcopy_history")).runs || [];
      S.fc.last = r || S.fc.history.at(-1) || null; S.fc.plan = null;
      if (r && !r.error_count) toast(dt("Copia terminada", "Copy finished"));
    } catch (e) { fail(e); }
    renderFastcopy();
  }
});
BOOT_HOOKS.push(async () => { S.fc.history = (await api("fastcopy_history")).runs || []; renderFastcopy(); });
