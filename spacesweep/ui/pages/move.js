"use strict";
/* Move heavy folders to another drive (junction left behind) + WinSxS cleanup through DISM. */

Object.assign(I18N.es, { mv: {
  nav: "Mover a otro disco", title: "Mover a otro disco",
  sub: "Pasa una carpeta pesada (modelos de IA, SDKs, cachés de compilación…) a otro disco y deja un enlace en su lugar: los programas la siguen encontrando en la misma ruta, pero ya no ocupa C:. Se puede deshacer.",
  how: "Cómo funciona: copia todo al otro disco, lee de vuelta cada archivo para comprobar que es idéntico, y solo entonces pone un enlace (junction) en su lugar. El original se guarda al lado: el espacio se recupera cuando pulses «Liberar original». Si algo falla, todo queda como estaba. Cierra el programa que usa la carpeta antes de moverla.",
  moved: "Carpetas movidas", none_moved: "Todavía no has movido ninguna carpeta.", now_at: "Ahora en", archived: "Archivada en", broken: "El enlace o la copia ya no existen: revisa",
  restore: "Traer de vuelta", restore_t: "¿Traer {name} de vuelta a {d}?", restore_b: "Se copiará de nuevo a su ruta original, se verificará y se borrará la copia del otro disco.",
  suggest: "Buenas candidatas", suggest_d: "Carpetas grandes que suelen vivir bien en otro disco.", none_suggest: "No se encontraron carpetas grandes típicas para mover.",
  other: "Mover otra carpeta…", move: "Mover", pick_drive: "Mover {name} a otro disco", to: "Disco destino", free: "{size} libres",
  checking: "Comprobando…", moving: "Moviendo… no cierres SpaceSweep", done: "Movida: {name} ahora está en {target} ({size}). El original sigue guardado.",
  kept: "El original sigue en {d} ({size}); recomendado hasta el {date}.", kept_ready: "El original sigue en {d} ({size}). Si todo va bien, ya puedes liberarlo.",
  free_o: "Liberar original", free_t: "¿Liberar el original de {name}?", free_b: "Primero compruebo que la copia en {target} se lee bien y sigue intacta. Después borro para siempre {old} ({size}). Esto no se puede deshacer.",
  freeing: "Comprobando la copia…", freed: "Liberados {size} en {d}.", best: "Recomendado para esta carpeta: {d}", old_left: "La copia tenía cambios nuevos y es la que volvió. El original antiguo sigue en {path}.",
  copy_missing: "No se podía leer la copia en {target}, así que volvió el original. Si cambiaste archivos después de mover, esos cambios están en esa copia: revísala antes de borrarla.",
  restored: "{name} volvió a {d}.", leftover: "La carpeta vieja no se pudo borrar del todo; bórrala a mano: {path}",
  no_drive: "No hay otro disco fijo con espacio.", k_ai: "IA", k_dev: "Desarrollo",
  dism: "Almacén de componentes de Windows (WinSxS)",
  dism_d: "La forma segura de reducir WinSxS es la herramienta oficial DISM. «Analizar» dice cuánto ocupa de verdad y si conviene limpiar; «Limpiar» quita versiones viejas de componentes ya reemplazados. Las actualizaciones instaladas se siguen pudiendo desinstalar. Requiere administrador y puede tardar varios minutos.",
  dism_analyze: "Analizar", dism_clean: "Limpiar con DISM", dism_need_admin: "Reinicia SpaceSweep como administrador para usar DISM.",
  dism_working: "DISM trabajando (puede tardar varios minutos)…", dism_rec: "Limpieza recomendada", dism_not_rec: "No hace falta limpiar",
  dism_freed: "DISM terminó: {size} liberados.", dism_t: "¿Limpiar WinSxS con DISM?",
  dism_b: "Ejecuta «Dism /Online /Cleanup-Image /StartComponentCleanup». No uses la PC para cosas pesadas mientras corre.",
  instead: "En vez de {p} completo: los programas y la configuración se quedan en C:.",
  r_runtime: "Ejecuta programas", r_config: "Tiene configuración", r_cache: "Caché", r_data: "Datos", r_hot: "Se usa a diario", r_path: "En el PATH", r_smoke: "Se comprueba",
  d_ssd: "SSD interno", d_hdd: "Disco interno (mecánico)", d_usb: "Dock / USB", d_unknown: "Interno", d_flaky: "se desconectó {n} veces esta semana", d_repair: "Windows lo marcó para reparar",
  lv_ok: "Seguro", lv_caution: "Con cuidado", lv_danger: "Riesgo: la app puede dejar de funcionar", lv_block: "No se permite",
  inspecting: "Revisando qué hay en la carpeta y el disco…", ack: "Entiendo que si el disco no está conectado, la app no funcionará hasta que lo conecte.",
  verified: "Comprobado: {n} archivos idénticos leídos a través del enlace.", smoke_ok: "{c} sigue funcionando.",
  find: "Buscar carpetas grandes", find_d: "Busca en tus carpetas qué puede salir de {d} y a qué disco conviene mandarlo. No mira Windows ni programas instalados, y no mueve nada.",
  find_btn: "Buscar", find_again: "Buscar otra vez", finding: "Buscando carpetas grandes…", found: "{n} carpetas, {size} que pueden salir de {d}. Buscado: {date}.", found_none: "No encontré carpetas de 500 MB o más que puedan salir de {d}.",
  c_archive: "Sin tocar hace {n} días", c_ai: "Modelos de IA", c_versions: "{n} versiones viejas; se quedan {keep}", c_project: "Proyecto parado hace {n} días",
  c_to: "Conviene {d}", c_nodisk: "Ningún disco sano con espacio", c_used: "Lo abre: {who}", c_refs: "Windows no respondió al buscar tareas y accesos directos: revisa que nada use estas carpetas.",
  mode_link: "Dejar un enlace: los programas la siguen encontrando en la misma ruta", mode_arch: "Solo archivar: deja de estar en {d}",
  ver_t: "¿Archivar {n} versiones viejas de {name}?", ver_b: "Pasan a {dest} dentro de una sola carpeta ({size}). Se quedan aquí: {keep}. Los originales se guardan en {d} hasta que pulses «Liberar original», y «Traer de vuelta» devuelve cada versión a su sitio.", ver_btn: "Archivar", ver_lost: "Windows no pudo guardar datos en {d} {n} veces en 30 días. La copia se comprueba entera, pero no dejes ahí tu única copia de algo irremplazable.", group: "{n} versiones de {p}",
  target_gone: "{d} no está conectado: {app} no encontrará sus archivos hasta que lo conectes.", safer_btn: "Mover solo {name}" },
});
Object.assign(I18N.en, { mv: {
  nav: "Move to another drive", title: "Move to another drive",
  sub: "Moves a heavy folder (AI models, SDKs, build caches…) to another drive and leaves a link in its place: programs still find it at the same path, but it no longer uses C:. Can be undone.",
  how: "How it works: copies everything to the other drive, reads every file back to check it's identical, and only then puts a link (junction) in its place. The original is kept next to it: the space comes back when you press \"Free original\". If anything fails, everything stays as it was. Close the program using the folder before moving it.",
  moved: "Moved folders", none_moved: "You haven't moved any folder yet.", now_at: "Now on", archived: "Archived on", broken: "The link or the copy is gone: check",
  restore: "Bring back", restore_t: "Bring {name} back to {d}?", restore_b: "It's copied back to its original path, verified, and the copy on the other drive is deleted.",
  suggest: "Good candidates", suggest_d: "Big folders that usually live happily on another drive.", none_suggest: "No typical big folders to move were found.",
  other: "Move another folder…", move: "Move", pick_drive: "Move {name} to another drive", to: "Target drive", free: "{size} free",
  checking: "Checking…", moving: "Moving… don't close SpaceSweep", done: "Moved: {name} now lives in {target} ({size}). The original is still kept.",
  kept: "The original is still on {d} ({size}); best kept until {date}.", kept_ready: "The original is still on {d} ({size}). If all is well, you can free it now.",
  free_o: "Free original", free_t: "Free the original of {name}?", free_b: "First I check that the copy in {target} reads well and is intact. Then I permanently delete {old} ({size}). This can't be undone.",
  freeing: "Checking the copy…", freed: "{size} freed on {d}.", best: "Recommended for this folder: {d}", old_left: "The copy had newer changes, so that's what came back. The older original is still in {path}.",
  copy_missing: "The copy in {target} couldn't be read, so the original came back. If you changed files after moving, those changes are in that copy: check it before deleting it.",
  restored: "{name} is back on {d}.", leftover: "The old folder couldn't be fully deleted; remove it by hand: {path}",
  no_drive: "No other fixed drive with free space.", k_ai: "AI", k_dev: "Dev",
  dism: "Windows component store (WinSxS)",
  dism_d: "The safe way to shrink WinSxS is Microsoft's DISM tool. Analyze tells you its real size and whether cleaning helps; Clean removes old versions of components that were replaced. Installed updates can still be uninstalled. Needs administrator and may take several minutes.",
  dism_analyze: "Analyze", dism_clean: "Clean with DISM", dism_need_admin: "Restart SpaceSweep as administrator to use DISM.",
  dism_working: "DISM working (may take several minutes)…", dism_rec: "Cleanup recommended", dism_not_rec: "No cleanup needed",
  dism_freed: "DISM finished: {size} freed.", dism_t: "Clean WinSxS with DISM?",
  dism_b: "Runs 'Dism /Online /Cleanup-Image /StartComponentCleanup'. Avoid heavy work on the PC while it runs.",
  instead: "Instead of the whole {p}: programs and settings stay on C:.",
  r_runtime: "Runs programs", r_config: "Has settings", r_cache: "Cache", r_data: "Data", r_hot: "Used daily", r_path: "On PATH", r_smoke: "Gets checked",
  d_ssd: "Internal SSD", d_hdd: "Internal disk (spinning)", d_usb: "Dock / USB", d_unknown: "Internal", d_flaky: "disconnected {n} times this week", d_repair: "Windows flagged it for repair",
  lv_ok: "Safe", lv_caution: "Careful", lv_danger: "Risk: the app may stop working", lv_block: "Not allowed",
  inspecting: "Checking what's in the folder and on the disk…", ack: "I understand that if the disk isn't connected, the app won't work until I connect it.",
  verified: "Checked: {n} identical files read through the link.", smoke_ok: "{c} still works.",
  find: "Find big folders", find_d: "Looks through your folders for what can leave {d} and which disk suits it. It skips Windows and installed programs, and moves nothing.",
  find_btn: "Search", find_again: "Search again", finding: "Looking for big folders…", found: "{n} folders, {size} that can leave {d}. Searched: {date}.", found_none: "No folders of 500 MB or more that can leave {d}.",
  c_archive: "Untouched for {n} days", c_ai: "AI models", c_versions: "{n} old versions; {keep} stay", c_project: "Project idle for {n} days",
  c_to: "Best on {d}", c_nodisk: "No healthy disk with room", c_used: "Opened by: {who}", c_refs: "Windows didn't answer when looking for tasks and shortcuts: check that nothing uses these folders.",
  mode_link: "Leave a link: programs still find it at the same path", mode_arch: "Just archive: it leaves {d}",
  ver_t: "Archive {n} old versions of {name}?", ver_b: "They go to {dest} inside a single folder ({size}). These stay here: {keep}. The originals are kept on {d} until you press \"Free original\", and \"Bring back\" returns each version to its place.", ver_btn: "Archive", ver_lost: "Windows failed to save data on {d} {n} times in 30 days. The copy is fully checked, but don't keep your only copy of something irreplaceable there.", group: "{n} versions of {p}",
  target_gone: "{d} isn't connected: {app} won't find its files until you plug it in.", safer_btn: "Move only {name}" },
});

S.mv = { moves: null, sugg: null, dism: null, cand: null };

function renderMove() {
  $("#page-move").innerHTML = head(t("mv.title"), t("mv.sub")) + `<div class="note">${icon("infoc")}<div>${t("mv.how")}</div></div>
    <div class="task hidden" id="mvJob"></div><div class="task hidden" id="mvTask"></div><div id="mvBody"></div>`;
  renderMoveBody();
}

function renderMoveBody() {
  const m = S.mv;
  let html = `<div class="card"><div class="row"><h2 class="grow">${icon("disk")}${t("mv.moved")}</h2>
      <button class="btn" data-act="mv-other">${icon("plus")}${t("mv.other")}</button></div>`;
  html += !m.moves ? empty(I18N[S.lang].common.working, "clock") : !m.moves.length ? `<p class="muted">${t("mv.none_moved")}</p>`
    : `<div class="tbl-wrap"><table><tbody>${m.moves.map((x, i) => `<tr><td><b style="overflow-wrap:anywhere">${esc(pp(x.src))}</b>
        ${x.app ? `<span class="small muted">${esc(x.app)}</span>` : ""}
        ${x.parent ? `<div class="small muted">${t("mv.group", { n: x.count, p: pp(x.parent) })}</div>` : ""}
        <div class="small muted">${(x.link ? x.linked : true) && x.target_ok ? `${t(x.link ? "mv.now_at" : "mv.archived")} <span class="mono">${esc(x.target)}</span>${x.usb ? ` <span class="badge b-warn">${t("mv.d_usb")}</span>` : ""}`
          : x.link && x.linked ? `<span class="badge b-danger wrap">${t("mv.target_gone", { d: x.target.slice(0, 2), app: x.app || base(x.src) })}</span>` : `<span class="badge b-danger">${t("mv.broken")}</span>`}</div>
        ${x.old_ok ? `<div class="small muted">${t(x.old_ready ? "mv.kept_ready" : "mv.kept", { d: x.src.slice(0, 2), size: size(x.size), date: date(x.keep_until) })}</div>
          <button class="btn sm ${x.old_ready ? "primary" : ""}" style="margin-top:6px" data-act="mv-free" data-i="${i}">${icon("trash")}${t("mv.free_o")}</button>` : ""}</td>
        <td class="num">${size(x.size)}</td><td class="small">${date(x.time)}</td>
        <td class="act">${openBtn(x.target)}<button class="btn sm" data-act="mv-restore" data-i="${i}">${icon("undo")}${t("mv.restore")}</button></td></tr>`).join("")}</tbody></table></div>`;
  html += "</div>" + candCard(m.cand);
  html += `<div class="card"><h2>${icon("brain")}${t("mv.suggest")}</h2><p class="lead">${t("mv.suggest_d")}</p>`;
  html += !m.sugg ? empty(I18N[S.lang].common.working, "clock") : !m.sugg.length ? `<p class="muted">${t("mv.none_suggest")}</p>`
    : `<div class="tbl-wrap"><table><tbody>${m.sugg.map((x, i) => `<tr><td><b>${esc(pp(x.path))}</b>${x.app ? ` <span class="small muted">${esc(x.app)}</span>` : ""}
        ${x.instead_of ? `<div class="small muted">${t("mv.instead", { p: pp(x.instead_of) })}</div>` : ""}
        <div class="row" style="gap:4px;margin-top:4px;flex-wrap:wrap">${mvRoleBadges(x)}</div></td>
        <td><span class="badge b-info">${t("mv.k_" + x.kind)}</span></td><td class="num">${size(x.size)}</td>
        <td class="act">${openBtn(x.path)}<button class="btn sm primary" data-act="mv-move" data-path="${esc(x.path)}">${t("mv.move")}</button></td></tr>`).join("")}</tbody></table></div>`;
  $("#mvBody").innerHTML = html + `</div>`;
}

function candCard(c) {
  const d = (c ? c.drive : "C:\\").slice(0, 2);
  let html = `<div class="card"><div class="row"><h2 class="grow">${icon("folder")}${t("mv.find")}</h2>
    <button class="btn ${c ? "" : "primary"}" data-act="cd-find">${t(c ? "mv.find_again" : "mv.find_btn")}</button></div>
    <p class="lead">${c && c.items.length ? t("mv.found", { n: c.items.length, size: size(c.total), d, date: date(c.time) }) : t(c ? "mv.found_none" : "mv.find_d", { d })}</p>`;
  if (c && c.refs_ok === false) html += `<div class="note warn">${icon("alert")}<div>${t("mv.c_refs")}</div></div>`;
  if (c && c.items.length) html += `<div class="tbl-wrap"><table><tbody>${c.items.map((x, i) => `<tr><td><b style="overflow-wrap:anywhere">${esc(pp(x.path))}</b>
      <div class="small muted">${t("mv.c_" + x.kind, { n: x.kind === "versions" ? x.names.length : x.days, keep: (x.keep || []).join(", ") })}</div>
      ${(x.used_by || []).length ? `<div class="small" style="color:var(--warn)">${t("mv.c_used", { who: x.used_by.slice(0, 4).join(", ") + (x.used_by.length > 4 ? "…" : "") })}</div>` : ""}
      <span class="badge ${x.dest ? "b-safe" : "b-warn"}" style="margin-top:4px">${x.dest ? t("mv.c_to", { d: x.dest + ":" }) : t("mv.c_nodisk")}</span> ${backBadge("undo")}</td>
      <td class="num">${size(x.size)}</td>
      <td class="act">${openBtn(x.path)}<button class="btn sm primary" data-act="cd-move" data-i="${i}" ${x.dest ? "" : "disabled"}>${t(x.kind === "versions" ? "mv.ver_btn" : "mv.move")}</button></td></tr>`).join("")}</tbody></table></div>`;
  return html + "</div>";
}

async function candReload() {
  try { S.mv.cand = await api("candidates_last"); } catch (e) { S.mv.cand = null; }
}

async function moveLoad(refresh = true) {
  try {
    await candReload();
    S.mv.moves = await api("move_list");
    renderMoveBody();
    if (S.mv.loading || (!refresh && S.mv.sugg)) return;
    S.mv.loading = true;
    S.mv.sugg = await runJob(api("move_suggestions"), $("#mvTask"), t("mv.checking")) || [];
    renderMoveBody();
  } catch (e) { fail(e); } finally { S.mv.loading = false; }
}

function mvRoleBadges(x) {
  const b = [];
  for (const r of x.roles || []) b.push(`<span class="badge ${r === "runtime" || r === "config" ? "b-warn" : "b-muted"}">${t("mv.r_" + r)}</span>`);
  if (x.on_path) b.push(`<span class="badge b-warn">${t("mv.r_path")}</span>`);
  if (x.hot) b.push(`<span class="badge b-muted">${t("mv.r_hot")}</span>`);
  if (x.smoke) b.push(`<span class="badge b-safe">${t("mv.r_smoke")}</span>`);
  return b.join("");
}

const MV_LEVEL = { ok: "b-safe", caution: "b-warn", danger: "b-danger", block: "b-never" };
const mvDriveKind = d => (d.usb ? "usb" : d.media === "ssd" ? "ssd" : d.media === "hdd" ? "hdd" : "unknown");
const mvRank = d => (d.usb ? 2 : 0) + (d.media === "ssd" ? 0 : 1);

async function mvDriveInfo() {
  if (S.mv.drv && Date.now() - S.mv.drv.at < 300000) return S.mv.drv;
  const res = await runJob(api("move_drives"), $("#mvTask"), t("mv.checking"));
  if (res) S.mv.drv = { at: Date.now(), ...res };
  return S.mv.drv;
}

async function mvShowSafety(src, root) {
  const box = $("#mvRisk"), yes = $(".modal [data-yes]");
  if (!box) return;
  const token = (S.mv.riskToken = (S.mv.riskToken || 0) + 1);
  box.innerHTML = `<div class="row muted small"><span class="spinner"></span>${t("mv.inspecting")}</div>`;
  if (yes) yes.disabled = true;
  let v;
  try {
    const start = await api("move_safety", src, root, S.mv.link);
    for (;;) {
      const j = await api("job", start);
      if (j.status === "done") { v = j.result; break; }
      if (j.status === "error" || j.status === "cancelled") throw new Error(j.error || j.status);
      await sleep(300);
    }
  } catch (e) { if (token === S.mv.riskToken) box.innerHTML = `<p class="small">${esc(e.message || e)}</p>`; return; }
  if (token !== S.mv.riskToken || !$("#mvRisk")) return;
  const better = !S.mv.touched && S.mv.link && v.best && v.best !== v.drive.letter && $(`.modal input[name="mvDrive"][value^="${v.best}:"]`);
  if (better) {  // the first look only guessed by disk type: now we know what the folder holds
    S.mv.touched = better.checked = true;
    S.mv.dest = better.value;
    return mvShowSafety(src, better.value);
  }
  S.mv.level = v.level;
  const lis = v.reasons.map(r => `<li>${L(r)}</li>`).join("");
  const safer = (v.info.safer || []).map(p => `<button class="btn sm" data-act="mv-safer" data-path="${esc(p)}">${t("mv.safer_btn", { name: base(p) })}</button>`).join("");
  box.innerHTML = `<div class="row" style="margin:10px 0 4px"><span class="badge ${MV_LEVEL[v.level]}">${t("mv.lv_" + v.level)}</span>
      ${v.info.app ? `<span class="small muted">${esc(v.info.app)}</span>` : ""}</div>
    ${v.best && v.best !== v.drive.letter ? `<p class="small" style="margin:6px 0"><b>${t("mv.best", { d: v.best + ":" })}</b></p>` : ""}
    ${lis ? `<ul class="small" style="margin:6px 0 8px 18px;padding:0;display:grid;gap:4px">${lis}</ul>` : ""}
    ${safer ? `<div class="row" style="gap:6px;flex-wrap:wrap">${safer}</div>` : ""}
    ${v.level === "danger" ? `<label class="row small" style="margin-top:10px"><input type="checkbox" id="mvAck">${t("mv.ack")}</label>` : ""}`;
  if (yes) yes.disabled = v.level === "block" || v.level === "danger";
  S.mv.ack = false;
}

async function moveFolder(src, opt = {}) {
  let info;
  try { info = await mvDriveInfo(); } catch (e) { return fail(e); }
  const letter = src[0].toUpperCase();
  const drives = Object.values((info && info.drives) || {}).filter(d => d.letter !== letter && d.letter !== info.system &&
    (d.fs || "").toUpperCase() === "NTFS").sort((a, b) => mvRank(a) - mvRank(b) || b.free - a.free);
  if (!drives.length) return toast(t("mv.no_drive"), true);
  const best = drives.find(d => d.letter === opt.dest) || drives.find(d => !d.dirty && !d.repair_requests) || drives[0];
  S.mv.dest = best.letter + ":\\";  // updated by the radio buttons (the dialog is gone once it resolves)
  S.mv.src = src; S.mv.switchTo = null; S.mv.level = null;
  S.mv.link = opt.link !== false; S.mv.touched = !!opt.dest;
  const label = d => (S.drives.find(x => x.letter === d.letter) || {}).label || "";
  const pending = modal({
    title: t("mv.pick_drive", { name: base(src) }),
    body: `<p class="muted small">${t("mv.how")}</p><label class="muted">${t("mv.to")}</label>
      <div style="display:grid;gap:6px;margin-top:6px">${drives.map(d => `<label class="row"><input type="radio" name="mvDrive" value="${esc(d.letter)}:\\" ${d === best ? "checked" : ""}>
        <b>${esc(d.letter)}:</b> ${esc(label(d))} <span class="badge ${d.usb ? "b-warn" : "b-muted"}">${t("mv.d_" + mvDriveKind(d))}</span>
        <span class="muted small">${t("mv.free", { size: size(d.free) })}</span>
        ${d.dirty || d.repair_requests ? `<span class="badge b-danger">${t("mv.d_repair")}</span>` : d.remounts >= 2 ? `<span class="small" style="color:var(--warn)">${t("mv.d_flaky", { n: d.remounts })}</span>` : ""}</label>`).join("")}</div>
      <div style="display:grid;gap:6px;margin-top:12px">${["link", "arch"].map(k => `<label class="row small"><input type="radio" name="mvMode" value="${k}" ${(k === "link") === S.mv.link ? "checked" : ""}> ${t("mv.mode_" + k, { d: letter + ":" })}</label>`).join("")}</div>
      <div id="mvRisk"></div>`,
    ok: t("mv.move"),
  });
  mvShowSafety(src, S.mv.dest);
  const pick = await pending;
  S.mv.riskToken++;
  if (!pick) { if (S.mv.switchTo) moveFolder(S.mv.switchTo); return; }
  const dest = S.mv.dest + "SpaceSweep";
  try {
    if (S.page !== "move") go("move");
    const res = await runJob(api("move_run", src, dest, S.mv.link, !!S.mv.ack), $("#mvJob"), t("mv.moving"));
    if (!res) return;
    toast(t("mv.done", { name: base(src), target: res.target, size: size(res.size) }));
    const ok = (res.smoke || []).filter(r => r.ok).map(r => r.cmd);
    if (S.mv.link) toast(t("mv.verified", { n: res.checked }) + (ok.length ? " " + t("mv.smoke_ok", { c: ok.join(", ") }) : ""));
    S.mv.drv = null;
    loadDrives();
    moveLoad();
  } catch (e) { fail(e); }
}

/* ---------- DISM card shown inside the Cleanup page (system drive only) */
function renderDismCard() {
  const box = $("#dismCard");
  if (!box) return;
  const d = S.mv.dism;
  const rows = d ? Object.entries(d).filter(([k]) => k !== "recommended").map(([k, v]) => `<tr><td class="small">${esc(k)}</td><td class="small">${esc(v)}</td></tr>`).join("") : "";
  box.innerHTML = `<div class="card"><h2>${icon("windows")}${t("mv.dism")}</h2><p class="lead">${t("mv.dism_d")}</p>
    ${S.info.admin ? `<div class="row"><button class="btn" data-act="dism-analyze">${t("mv.dism_analyze")}</button>
      <button class="btn primary" data-act="dism-clean">${icon("sweep")}${t("mv.dism_clean")}</button>
      ${d ? `<span class="badge ${d.recommended ? "b-warn" : "b-safe"}">${d.recommended ? t("mv.dism_rec") : t("mv.dism_not_rec")}</span>` : ""}</div>
      ${rows ? `<div class="tbl-wrap" style="margin-top:12px"><table><tbody>${rows}</tbody></table></div>` : ""}`
      : `<p class="muted small">${t("mv.dism_need_admin")}</p>`}</div>`;
}

CHANGE_HOOKS.push(el => {
  if (el.name === "mvMode") { S.mv.link = el.value === "link"; mvShowSafety(S.mv.src, S.mv.dest); }
  if (el.name === "mvDrive") { S.mv.touched = true; S.mv.dest = el.value; mvShowSafety(S.mv.src, el.value); }
  if (el.id === "mvAck") { S.mv.ack = el.checked; const yes = $(".modal [data-yes]"); if (yes && S.mv.level === "danger") yes.disabled = !el.checked; }
});
PAGE_RENDERERS.push(renderMove);
PAGE_ENTER.move = () => moveLoad(false);
Object.assign(ACTIONS, {
  "mv-move": el => moveFolder(el.dataset.path),
  "mv-safer": el => { S.mv.switchTo = el.dataset.path; const no = $(".modal [data-no]"); if (no) no.click(); },
  "cd-find": async () => {
    try {
      const res = await runJob(api("candidates_find", (S.mv.cand && S.mv.cand.drive) || "C:\\"), $("#mvJob"), t("mv.finding"));
      if (res) { S.mv.cand = res; renderMoveBody(); }
    } catch (e) { fail(e); }
  },
  "cd-move": async el => {
    const x = S.mv.cand.items[+el.dataset.i];
    if (x.kind !== "versions") return moveFolder(x.path, { dest: x.dest, link: x.link });
    const ok = await modal({ title: t("mv.ver_t", { n: x.names.length, name: base(x.path) }), ok: t("mv.ver_btn"),
      body: `<p style="overflow-wrap:anywhere">${t("mv.ver_b", { dest: x.dest + ":\\SpaceSweep", size: size(x.size), keep: x.keep.join(", "), d: x.path.slice(0, 2) })}</p><p>${backBadge("undo")}</p>${x.dest_lost ? `<div class="note warn">${icon("alert")}<div>${t("mv.ver_lost", { d: x.dest + ":", n: x.dest_lost })}</div></div>` : ""}` });
    if (!ok) return;
    try {
      const res = await runJob(api("versions_archive", x.path, x.names, x.dest + ":\\SpaceSweep"), $("#mvJob"), t("mv.moving"));
      if (!res) return;
      toast(t("mv.done", { name: base(x.path), target: res.target, size: size(res.size) }));
      loadDrives(); moveLoad();
    } catch (e) { fail(e); }
  },
  "mv-other": async () => { const p = await pickFolder(); if (p) moveFolder(p); },
  "ex-move": el => moveFolder(el.dataset.path),
  "mv-restore": async el => {
    const x = S.mv.moves[+el.dataset.i];
    const ok = await modal({ title: t("mv.restore_t", { name: base(x.src), d: x.src.slice(0, 2) }), body: `<p>${t("mv.restore_b")}</p>`, ok: t("mv.restore") });
    if (!ok) return;
    try {
      const res = await runJob(api("move_restore", x.src), $("#mvJob"), t("mv.moving"));
      if (res) {
        toast(t("mv.restored", { name: base(x.src), d: x.src.slice(0, 2) }));
        if (res.copy_missing) toast(t("mv.copy_missing", { target: x.target }), true);
        if (res.old) toast(t("mv.old_left", { path: res.old }), true);
        loadDrives(); moveLoad();
      }
    } catch (e) { fail(e); }
  },
  "mv-free": async el => {
    const x = S.mv.moves[+el.dataset.i];
    const ok = await modal({ title: t("mv.free_t", { name: base(x.src) }), okClass: "danger", ok: t("mv.free_o"),
      body: `<p style="overflow-wrap:anywhere">${t("mv.free_b", { target: x.target, old: x.old, size: size(x.size) })}</p>` });
    if (!ok) return;
    try {
      const res = await runJob(api("move_free", x.src), $("#mvJob"), t("mv.freeing"));
      if (!res) return;
      toast(t("mv.freed", { size: size(res.freed), d: x.src.slice(0, 2) }));
      if (res.leftover) toast(t("mv.leftover", { path: res.leftover }), true);
      loadDrives(); moveLoad();
    } catch (e) { fail(e); }
  },
  "dism-analyze": async () => {
    try {
      const res = await runJob(api("dism_analyze"), $("#clTask"), t("mv.dism_working"));
      if (res) { S.mv.dism = res; renderDismCard(); }
    } catch (e) { fail(e); }
  },
  "dism-clean": async () => {
    const ok = await modal({ title: t("mv.dism_t"), body: `<p>${t("mv.dism_b")}</p>`, ok: t("mv.dism_clean") });
    if (!ok) return;
    try {
      const res = await runJob(api("dism_cleanup"), $("#clTask"), t("mv.dism_working"));
      if (res) { toast(t("mv.dism_freed", { size: size(res.freed) })); loadDrives(); }
    } catch (e) { fail(e); }
  },
});
