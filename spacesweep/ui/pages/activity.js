"use strict";
/* Activity: everything SpaceSweep did, with Undo where it is possible. */

Object.assign(I18N.es, { act: {
  nav: "Actividad", title: "Actividad",
  sub: "Todo lo que SpaceSweep borró, movió o cambió en esta PC, también lo que hizo solo. Si algo se puede deshacer, el botón está aquí.",
  none: "Todavía no hay nada. El registro empieza con la versión 1.10: lo anterior no aparece.",
  total: "Acciones", freed: "Espacio liberado", all: "Todo", auto: "Lo que hizo solo", can: "Se puede deshacer",
  auto_b: "Automático", undo: "Deshacer", undo_r: "Devolver de la Papelera", files: "Ver archivos", hide: "Ocultar", n_files: "{n} archivos",
  first: "Se muestran los {n} más grandes de {m}.", undone: "Deshecho el {date}", undone_part: "Deshecho en parte el {date}: {n} no se pudieron devolver",
  no_undo: "No se puede recuperar", still_there: "La carpeta sigue en el otro disco", comes_back: "Los programas lo vuelven a crear o a descargar", cancelled: "Cancelado a medias", error: "No se completó",
  missing: "{n} no llegaron a la Papelera (no cabían o ese disco no tiene) y no se pueden devolver.",
  ask_t: "¿Deshacer esto?", ask_recycle: "Los archivos vuelven a la carpeta donde estaban. Si ya hay otro con el mismo nombre, no se toca.",
  ask_move: "La carpeta vuelve a su sitio original y se quita la copia del otro disco. Si es grande, puede tardar.",
  ask_organize: "Cada archivo vuelve a la carpeta donde estaba.", ask_compress: "La carpeta vuelve a su tamaño normal en el disco.",
  ask_startup: "Vuelve a quedar como estaba. Si es un servicio o vale para todos los usuarios, Windows te pedirá permiso.", ask_disk_on: "Windows vuelve a encender el disco. Te pedirá permiso.",
  undoing: "Deshaciendo…", ok: "Deshecho.", part: "Se devolvieron {n}; {m} no se pudieron.", see: "Ver en Actividad",
  k_clean: "Limpieza de cachés y temporales", k_recycle: "Enviado a la Papelera", k_delete: "Borrado para siempre", k_bin_empty: "Papelera vaciada (más de {days} días)",
  k_move: "Carpeta movida a otro disco", k_archive: "Carpeta archivada en otro disco", k_move_back: "Carpeta traída de vuelta", k_move_free: "Original borrado después de mover",
  k_organize: "Archivos ordenados en carpetas", k_hardlink: "Duplicados unidos en uno solo", k_compress: "Carpeta comprimida", k_decompress: "Carpeta descomprimida",
  k_copy: "Copia a otro disco", k_repair: "Disco reparado con Windows", k_usb_suspend: "Ahorro de energía USB apagado", k_disk_off: "Disco apagado", k_disk_on: "Disco encendido",
  k_shellmenu_on: "Menú del Explorador añadido", k_shellmenu_off: "Menú del Explorador quitado", k_restore_point: "Punto de restauración más viejo borrado",
  k_startup_on: "Activado al iniciar Windows", k_startup_off: "Desactivado al iniciar Windows", k_app_close: "Programa cerrado", k_dism: "Limpieza de componentes de Windows",
  k_uninstall: "Desinstalador abierto", k_docker: "Limpieza de Docker", k_wsl_sparse: "Disco de Linux que se encoge solo, activado", k_ai_model: "Modelo de IA borrado" },
  pr: { what: "Qué es", effect: "Si lo quitas", back: "¿Tiene vuelta atrás?", why: "Por qué lo propone", files: "Archivos que se borrarían", files_btn: "Ver archivos", loading: "Buscando los archivos…",
  none: "Ahora mismo no hay nada que borrar aquí.", first: "Los {n} más grandes de {m}. En total, {size}.",
  b_rebuild: "Se crea solo", b_download: "Se vuelve a descargar", b_gone: "No se recupera", b_bin: "Queda en la Papelera", b_undo: "Se puede deshacer",
  d_rebuild: "No hace falta: el programa lo vuelve a crear cuando lo necesita.", d_download: "No desde la app, pero se puede descargar otra vez de internet.",
  d_gone: "No. Se borra para siempre.", d_bin: "Sí. Puedes devolverlo desde Actividad mientras siga en la Papelera.", d_undo: "Sí, con «Traer de vuelta» o desde Actividad.",
  w_unused: "Nadie lo ha tocado en varios días. Si algún programa lo tiene abierto, se salta.", w_report: "Son informes de fallos que ya pasaron; Windows no los usa para funcionar.",
  w_yours: "Tú ya lo borraste. Revísalo antes por si quieres algo de vuelta.", w_copy: "Es una copia de trabajo que el programa guarda para ir más rápido, no es algo tuyo.",
  w_internet: "Ya se usó o se puede conseguir de nuevo; guardarlo solo ahorra una descarga.",
  gone_n: "{size} no se puede recuperar", gone_l: "Esto no tiene vuelta atrás:" },
});
Object.assign(I18N.en, { act: {
  nav: "Activity", title: "Activity",
  sub: "Everything SpaceSweep deleted, moved or changed on this PC, including what it did on its own. If something can be undone, the button is here.",
  none: "Nothing yet. The log starts with version 1.10: earlier actions aren't listed.",
  total: "Actions", freed: "Space freed", all: "All", auto: "Done on its own", can: "Can be undone",
  auto_b: "Automatic", undo: "Undo", undo_r: "Bring back from the Recycle Bin", files: "Show files", hide: "Hide", n_files: "{n} files",
  first: "Showing the {n} biggest of {m}.", undone: "Undone on {date}", undone_part: "Partly undone on {date}: {n} couldn't be brought back",
  no_undo: "Can't be recovered", still_there: "The folder is still on the other disk", comes_back: "Programs recreate it or download it again", cancelled: "Cancelled halfway", error: "Not completed",
  missing: "{n} never reached the Recycle Bin (too big, or that drive has none) and can't be brought back.",
  ask_t: "Undo this?", ask_recycle: "The files return to the folder they were in. If something with the same name is there now, it's left alone.",
  ask_move: "The folder returns to its original place and the copy on the other drive is removed. A big folder may take a while.",
  ask_organize: "Each file returns to the folder it was in.", ask_compress: "The folder returns to its normal size on disk.",
  ask_startup: "It goes back to how it was. For services and entries for all users, Windows will ask for permission.", ask_disk_on: "Windows turns the disk back on. It will ask for permission.",
  undoing: "Undoing…", ok: "Undone.", part: "{n} brought back; {m} couldn't be.", see: "See in Activity",
  k_clean: "Caches and temp files cleaned", k_recycle: "Sent to the Recycle Bin", k_delete: "Deleted forever", k_bin_empty: "Recycle Bin emptied (older than {days} days)",
  k_move: "Folder moved to another drive", k_archive: "Folder archived on another drive", k_move_back: "Folder brought back", k_move_free: "Original deleted after moving",
  k_organize: "Files sorted into folders", k_hardlink: "Duplicates merged into one", k_compress: "Folder compressed", k_decompress: "Folder decompressed",
  k_copy: "Copy to another drive", k_repair: "Disk repaired with Windows", k_usb_suspend: "USB power saving turned off", k_disk_off: "Disk turned off", k_disk_on: "Disk turned on",
  k_shellmenu_on: "Explorer menu added", k_shellmenu_off: "Explorer menu removed", k_restore_point: "Oldest restore point deleted",
  k_startup_on: "Turned on at sign-in", k_startup_off: "Turned off at sign-in", k_app_close: "Program closed", k_dism: "Windows component cleanup",
  k_uninstall: "Uninstaller opened", k_docker: "Docker cleanup", k_wsl_sparse: "Self-shrinking Linux disk turned on", k_ai_model: "AI model deleted" },
  pr: { what: "What it is", effect: "If you remove it", back: "Can it be undone?", why: "Why it's suggested", files: "Files that would be deleted", files_btn: "Show files", loading: "Looking for the files…",
  none: "There's nothing to delete here right now.", first: "The {n} biggest of {m}. {size} in total.",
  b_rebuild: "Recreates itself", b_download: "Downloads again", b_gone: "Can't be recovered", b_bin: "Stays in the Recycle Bin", b_undo: "Can be undone",
  d_rebuild: "No need: the program recreates it when it needs it.", d_download: "Not from the app, but it can be downloaded again.",
  d_gone: "No. It's deleted forever.", d_bin: "Yes. You can bring it back from Activity while it's still in the Recycle Bin.", d_undo: "Yes, with \"Bring back\" or from Activity.",
  w_unused: "Nothing has touched it for days. If a program has it open, it is skipped.", w_report: "They're reports of past crashes; Windows doesn't need them to work.",
  w_yours: "You already deleted it. Look inside first in case you want something back.", w_copy: "It's a working copy the program keeps to be faster, not something of yours.",
  w_internet: "It was already used or can be obtained again; keeping it only saves a download.",
  gone_n: "{size} can't be recovered", gone_l: "This can't be undone:" },
});

/* ---------- the same card for every proposal */
const BACK_CLASS = { rebuild: "b-safe", download: "b-info", gone: "b-warn", bin: "b-safe", undo: "b-safe" };
const backBadge = back => back ? `<span class="badge ${BACK_CLASS[back]}">${t("pr.b_" + back)}</span>` : "";
/* what / effect / why arrive as ready HTML */
function proposalCard({ what, effect, back, why }) {
  return `<dl class="proposal">${[["what", what], ["effect", effect], ["back", back && t("pr.d_" + back)], ["why", why]]
    .filter(r => r[1]).map(([k, v]) => `<dt>${t("pr." + k)}</dt><dd>${v}</dd>`).join("")}</dl>`;
}
const fileList = items => `<div class="subpaths filelist">${items.map(([p, s]) =>
  `<div><span class="path">${esc(pp(p))}</span>${s ? `<span class="num small">${size(s)}</span>` : ""}</div>`).join("")}</div>`;

/* ---------- page */
S.act = { res: null, filter: "all", open: new Map() };
const actWhen = sec => new Date(sec * 1000).toLocaleString(S.lang === "es" ? "es-PR" : "en-US", { dateStyle: "medium", timeStyle: "short" });

function renderActivity() {
  $("#page-activity").innerHTML = head(t("act.title"), t("act.sub")) + `<div class="task hidden" id="actTask"></div><div id="actBody"></div>`;
  renderActivityBody();
}

function actRow(e) {
  const open = S.act.open.get(e.id);
  const badges = [];
  if (e.auto) badges.push(`<span class="badge b-info">${t("act.auto_b")}</span>`);
  if (e.status !== "done") badges.push(`<span class="badge b-warn">${t("act." + e.status)}</span>`);
  if (e.undone) badges.push(`<span class="badge b-muted">${t(e.undone.failed ? "act.undone_part" : "act.undone", { date: actWhen(e.undone.time), n: e.undone.failed })}</span>`);
  else if (["clean", "delete", "bin_empty", "move_free"].includes(e.kind)) badges.push(`<span class="badge b-muted">${t(e.comes_back ? "act.comes_back" : e.kind === "move_free" ? "act.still_there" : "act.no_undo")}</span>`);
  const undo = e.can_undo ? `<button class="btn sm" data-act="act-undo" data-id="${e.id}">${icon("undo")}${t(e.undo_type === "recycle" ? "act.undo_r" : "act.undo")}</button>` : "";
  let html = `<tr><td><b>${t("act.k_" + e.kind, { days: e.days })}</b>
      ${e.subject ? `<div class="path">${esc(pp(e.subject))}${e.target ? " → " + esc(pp(e.target)) : ""}</div>` : ""}
      <div class="small muted">${actWhen(e.time)}${e.files ? " · " + t("act.n_files", { n: num(e.files) }) : ""}</div>
      ${e.missing ? `<div class="small" style="color:var(--warn)">${t("act.missing", { n: num(e.missing) })}</div>` : ""}
      ${e.note ? `<div class="small muted">${esc(e.note)}</div>` : ""}
      ${badges.length ? `<div class="row" style="margin-top:6px">${badges.join("")}</div>` : ""}</td>
    <td class="num">${e.size ? size(e.size) : ""}</td>
    <td class="act">${e.listed ? `<button class="btn ghost sm" data-act="act-files" data-id="${e.id}">${t(open ? "act.hide" : "act.files")}</button>` : ""}${undo}</td></tr>`;
  if (open) html += `<tr class="details-row"><td colspan="3">${open.parts.length ? `<ul class="small">${open.parts.map(p => `<li>${L(p.name)}: ${size(p.freed)} · ${t("act.n_files", { n: num(p.deleted) })}</li>`).join("")}</ul>` : ""}
    ${open.files > open.items.length ? `<p class="small muted">${t("act.first", { n: num(open.items.length), m: num(open.files) })}</p>` : ""}${fileList(open.items.slice(0, 500))}</td></tr>`;
  return html;
}

function renderActivityBody() {
  const r = S.act.res, el = $("#actBody");
  if (!el) return;
  if (!r) { el.innerHTML = ""; return; }
  if (!r.entries.length) { el.innerHTML = `<div class="card">${empty(t("act.none"), "history")}</div>`; return; }
  const show = r.entries.filter(e => S.act.filter === "all" || (S.act.filter === "auto" ? e.auto : e.can_undo));
  el.innerHTML = `<div class="stats">${stat(t("act.total"), num(r.count), "", "history")}${stat(t("act.freed"), size(r.freed), "accent", "sweep")}</div>
    <div class="card"><div class="row" style="margin-bottom:10px">${["all", "can", "auto"].map(f => `<button class="chip ${S.act.filter === f ? "on" : ""}" data-act="act-filter" data-f="${f}">${t("act." + f)}</button>`).join("")}</div>
    ${show.length ? `<div class="tbl-wrap"><table><tbody>${show.map(actRow).join("")}</tbody></table></div>` : `<p class="muted">—</p>`}</div>`;
}

async function activityLoad() {
  try { S.act.res = await api("activity_list"); renderActivityBody(); } catch (e) { fail(e); }
}

PAGE_RENDERERS.push(renderActivity);
PAGE_ENTER.activity = () => { S.act.open.clear(); activityLoad(); };
Object.assign(ACTIONS, {
  "act-filter": el => { S.act.filter = el.dataset.f; renderActivityBody(); },
  "act-files": async el => {
    const id = el.dataset.id;
    try {
      S.act.open.has(id) ? S.act.open.delete(id) : S.act.open.set(id, await api("activity_detail", id));
      renderActivityBody();
    } catch (e) { fail(e); }
  },
  "act-undo": async el => {
    const e = S.act.res.entries.find(x => x.id === el.dataset.id);
    const ok = await modal({ title: t("act.ask_t"), ok: t("act.undo"),
      body: `<p><b>${t("act.k_" + e.kind)}</b></p>${e.subject ? `<p class="path">${esc(pp(e.subject))}</p>` : ""}<p>${t("act.ask_" + e.undo_type)}</p>` });
    if (!ok) return;
    try {
      const res = await runJob(api("activity_undo", e.id), $("#actTask"), t("act.undoing"));
      if (res && res.failed) await modal({ title: t("act.part", { n: num(res.ok), m: num(res.failed) }), cancel: false, ok: t("common.close"), body: `<ul class="small">${res.errors.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` });
      else if (res) toast(t("act.ok"));
      loadDrives();
    } catch (err) { fail(err); }
    activityLoad();
  },
  "cl-files": async el => {
    const id = el.dataset.id;
    try {
      const r = await runJob(api("cleanup_preview", id, S.cl.drive), $("#clTask"), t("pr.loading"));
      if (!r) return;
      const it = S.cl.result.items.find(i => i.id === id);
      await modal({ title: t("pr.files"), cancel: false, ok: t("common.close"), body: `<p><b>${L(it.name)}</b></p>` + (r.items.length
        ? `<p class="small muted">${t("pr.first", { n: num(r.items.length), m: num(r.files), size: size(r.size) })}</p>${fileList(r.items)}` : `<p>${t("pr.none")}</p>`) });
    } catch (e) { fail(e); }
  },
});
