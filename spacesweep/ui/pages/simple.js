"use strict";
/* Simple mode: one page, one button. Only what programs recreate or download again; the engine enforces it. */

Object.assign(I18N.es, { si: {
  to_adv: "Modo avanzado", to_simple: "Modo sencillo",
  s_ok: "Tu PC tiene espacio de sobra", s_mid: "El espacio se está llenando", s_low: "Te queda muy poco espacio", free_of: "{free} libres de {total}",
  promise: "Solo se borra lo que los programas vuelven a crear o a descargar. Tus fotos, documentos, contraseñas y programas no se tocan.",
  scan: "Buscar qué puedo liberar", scanning: "Buscando… esto no borra nada.", cleaning: "Liberando espacio…",
  found: "Puedes liberar {size}", list: "Esto es lo que se borraría:", go: "Liberar {size}", again: "Buscar otra vez",
  close: "Para liberar todo, cierra antes: {apps}. Lo que esté en uso se salta.",
  nothing: "Está todo limpio. No hay nada que valga la pena borrar.",
  done: "Liberaste {size}", done_b: "Ahora tienes {free} libres.", skipped: "{n} archivos estaban en uso y se dejaron como estaban.", none_freed: "No se pudo borrar nada: estaba todo en uso. Cierra tus programas y prueba otra vez.",
  see: "Ver qué se borró",
  more: "¿Necesitas más espacio?", bin: "Papelera", bin_d: "Tienes {size} en archivos que ya borraste. Mira si quieres alguno antes de vaciarla.", bin_b: "Abrir la Papelera",
  apps: "Programas que no usas", apps_d: "Windows te enseña cuánto ocupa cada uno y te deja quitarlo.", apps_b: "Ver programas",
  adv: "Todas las herramientas", adv_d: "Duplicados, carpetas grandes, juegos y más. Aquí decides tú cada cosa.",
  mv_c: "Mover una carpeta grande", mv_cd: "Pásala a otro disco. La sigues abriendo desde el mismo sitio.", mv_cb: "Buscar carpetas",
  mv_t: "Mover una carpeta a otro disco", mv_finding: "Buscando carpetas grandes… puede tardar un minuto. No se mueve nada.",
  mv_big: "«{name}» ocupa {size}", mv_why_archive: "No cambias nada dentro desde hace {n} días.", mv_why_ai: "Son modelos de inteligencia artificial.",
  mv_to: "Puede ir a {d}, un disco interno de tu PC con {free} libres.",
  mv_1: "Se copia y se comprueba cada archivo. Puede tardar varios minutos.", mv_2: "La sigues abriendo desde el mismo sitio de siempre.", mv_3: "La original se queda en {c} hasta que tú digas. El espacio se libera en ese momento.",
  mv_go: "Mover a {d}", mv_look: "Ver la carpeta", mv_next: "Otra carpeta", mv_moving: "Copiando y comprobando… no apagues el PC.", mv_close: "Cierra antes los programas que usen esta carpeta.",
  mv_none: "No encontré ninguna carpeta de más de 1 GB que se pueda mover con total seguridad.", mv_disk: "Para esto hace falta otro disco dentro del PC, con espacio y sin fallos recientes. Los discos USB no sirven: si se desconectan, la carpeta deja de abrirse.",
  mv_refs: "Windows no respondió al comprobar qué programas usan tus carpetas. Prueba otra vez en un rato.", mv_failed: "No se movió nada", mv_adv: "En el modo avanzado puedes ver más opciones.",
  p_t: "Falta un paso: «{name}» ya está en {d}", p_b: "Ábrela y mira que esté todo. Si va bien, borra la copia vieja de {c} y recuperas {size}. No hay prisa.",
  p_note: "No borres la carpeta «SpaceSweep» de {d} Ahí están tus archivos.", p_open: "Abrir y comprobar", p_free: "Liberar {size}", p_back: "Traer de vuelta",
  p_gt: "No encuentro «{name}» en {d}", p_gone: "¿Está conectado el disco? No perdiste nada: la original sigue en {c} y puedes traerla de vuelta.",
  p_ft: "¿Borrar la copia vieja de «{name}»?", p_fb: "Antes compruebo otra vez que todo esté bien en {d}. Después borro la copia vieja de {c} para siempre. Desde Actividad aún podrás traer la carpeta de vuelta.",
  p_freeing: "Comprobando la copia y liberando espacio…", p_backing: "Trayendo la carpeta de vuelta…", p_backed: "«{name}» está otra vez en {c}.", p_left: "Una parte de la copia vieja no se pudo borrar: {path}",
  bar: "Esta página es del modo avanzado.", back: "Volver al inicio", updated: "SpaceSweep se actualizó a la versión {v}." },
});
Object.assign(I18N.en, { si: {
  to_adv: "Advanced mode", to_simple: "Simple mode",
  s_ok: "Your PC has plenty of space", s_mid: "Space is filling up", s_low: "You have very little space left", free_of: "{free} free of {total}",
  promise: "Only what programs recreate or download again is deleted. Your photos, documents, passwords and programs aren't touched.",
  scan: "Find what I can free", scanning: "Looking… nothing is deleted yet.", cleaning: "Freeing space…",
  found: "You can free {size}", list: "This is what would be deleted:", go: "Free {size}", again: "Search again",
  close: "To free everything, close these first: {apps}. Anything in use is skipped.",
  nothing: "All clean. There's nothing worth deleting.",
  done: "You freed {size}", done_b: "You now have {free} free.", skipped: "{n} files were in use and were left as they were.", none_freed: "Nothing could be deleted: it was all in use. Close your programs and try again.",
  see: "See what was deleted",
  more: "Need more space?", bin: "Recycle Bin", bin_d: "It holds {size} of files you already deleted. Check whether you want any before emptying it.", bin_b: "Open the Recycle Bin",
  apps: "Programs you don't use", apps_d: "Windows shows how much space each one takes and lets you remove it.", apps_b: "See programs",
  adv: "All the tools", adv_d: "Duplicates, big folders, games and more. You decide on each thing.",
  mv_c: "Move a big folder", mv_cd: "Put it on another disk. You still open it from the same place.", mv_cb: "Find folders",
  mv_t: "Move a folder to another disk", mv_finding: "Looking for big folders… it can take a minute. Nothing is moved.",
  mv_big: "\"{name}\" takes {size}", mv_why_archive: "You haven't changed anything inside for {n} days.", mv_why_ai: "It holds artificial intelligence models.",
  mv_to: "It can go to {d}, a disk inside your PC with {free} free.",
  mv_1: "Every file is copied and checked. It can take several minutes.", mv_2: "You still open it from the same place as always.", mv_3: "The original stays on {c} until you say so. The space is freed at that moment.",
  mv_go: "Move to {d}", mv_look: "See the folder", mv_next: "Another folder", mv_moving: "Copying and checking… don't turn off the PC.", mv_close: "First close any program using this folder.",
  mv_none: "I found no folder over 1 GB that can be moved with complete safety.", mv_disk: "This needs another disk inside the PC, with room and no recent errors. USB disks won't do: if they're unplugged, the folder stops opening.",
  mv_refs: "Windows didn't answer when checking which programs use your folders. Try again in a while.", mv_failed: "Nothing was moved", mv_adv: "Advanced mode shows more options.",
  p_t: "One step left: \"{name}\" is now on {d}", p_b: "Open it and check that everything is there. If it's fine, delete the old copy on {c} and get {size} back. There's no rush.",
  p_note: "Don't delete the \"SpaceSweep\" folder on {d} Your files are there.", p_open: "Open and check", p_free: "Free {size}", p_back: "Bring back",
  p_gt: "I can't find \"{name}\" on {d}", p_gone: "Is the disk connected? Nothing is lost: the original is still on {c} and you can bring it back.",
  p_ft: "Delete the old copy of \"{name}\"?", p_fb: "First I check again that everything is fine on {d}. Then I delete the old copy on {c} for good. You can still bring the folder back from Activity.",
  p_freeing: "Checking the copy and freeing space…", p_backing: "Bringing the folder back…", p_backed: "\"{name}\" is back on {c}.", p_left: "Part of the old copy couldn't be deleted: {path}",
  bar: "This page belongs to advanced mode.", back: "Back to Home", updated: "SpaceSweep was updated to version {v}." },
});

S.si = { res: null, report: null, busy: false, move: null, pend: [] };  // move: { res, i, err } while that card is open

function renderSimpleHome() {
  const s = S.si, el = $("#page-home");
  if (s.busy) return;  // a refresh of the drive list must not wipe the progress box
  const d = S.drives.find(x => x.system);
  const free = d && d.total ? d.free / d.total : 1;
  const level = free < 0.1 ? "low" : free < 0.2 ? "mid" : "ok";
  let html = d ? `<div class="si-disk"><h1>${t("si.s_" + level)}</h1><div class="bar ${level === "ok" ? "" : level}"><i style="width:${((1 - free) * 100).toFixed(1)}%"></i></div>
    <p class="muted">${t("si.free_of", { free: size(d.free), total: size(d.total) })}</p></div>` : "";
  html += s.pend.map(pendCard).join("");
  html += `<div class="card si-main">`;
  if (s.move) html += moveCard(s.move);
  else if (s.report) {
    const freed = s.report.items.reduce((a, i) => a + i.freed, 0), skipped = s.report.items.reduce((a, i) => a + i.skipped, 0);
    html += freed ? `<h2>${icon("check")}${t("si.done", { size: size(freed) })}</h2><p>${t("si.done_b", { free: size(s.report.free_after) })}</p>` : `<p>${t("si.none_freed")}</p>`;
    if (freed && skipped) html += `<p class="small muted">${t("si.skipped", { n: num(skipped) })}</p>`;
    html += `<div class="row">${freed ? `<button class="btn primary" data-act="nav" data-page="activity">${t("si.see")}</button>` : ""}<button class="btn" data-act="si-scan">${t("si.again")}</button></div>`;
  } else if (s.res && s.res.items.length) {
    const apps = [...new Set(s.res.items.flatMap(i => i.running).map(appName))];
    html += `<h2>${t("si.found", { size: size(s.res.total) })}</h2><p class="muted">${t("si.list")}</p>
      <div class="si-list">${s.res.items.map(i => `<div><span class="grow">${L(i.plain)}</span>${backBadge(i.back)}<b class="num">${size(i.size)}</b></div>`).join("")}</div>
      ${apps.length ? `<div class="note">${icon("infoc")}<div>${t("si.close", { apps: apps.join(", ") })}</div></div>` : ""}
      <button class="btn primary si-big" data-act="si-clean">${icon("sweep")}${t("si.go", { size: size(s.res.total) })}</button>`;
  } else if (s.res) {
    html += `<h2>${icon("check")}${t("si.nothing")}</h2><button class="btn" data-act="si-scan">${t("si.again")}</button>`;
  } else {
    html += `<button class="btn primary si-big" data-act="si-scan">${icon("sweep")}${t("si.scan")}</button>`;
  }
  html += `<div class="task si-task hidden" id="siTask"></div>${s.move ? "" : `<p class="small muted si-promise">${icon("shield")}<span>${t("si.promise")}</span></p>`}</div>`;
  const bin = s.res && s.res.bin;
  const more = [s.move || s.pend.length ? null : ["disk", "mv_c", {}, `data-act="si-mv"`], bin ? ["trash", "bin", { size: size(bin) }, `data-act="tool" data-tool="recyclebin"`] : null, ["app", "apps", {}, `data-act="tool" data-tool="apps"`]].filter(Boolean);
  html += `<div class="section-title"><h3>${t("si.more")}</h3></div><div class="features">${more.map(([ic, k, vars, attr]) =>
    `<div class="feature si-more">${icon(ic)}<div><b>${t("si." + k)}</b><span>${t(k === "mv_c" ? "si.mv_cd" : `si.${k}_d`, vars)}</span><button class="btn sm" ${attr}>${t(k === "mv_c" ? "si.mv_cb" : `si.${k}_b`)}</button></div></div>`).join("")}
    <div class="feature si-more">${icon("folder")}<div><b>${t("si.adv")}</b><span>${t("si.adv_d")}</span><button class="btn sm" data-act="si-mode">${t("si.to_adv")}</button></div></div></div>`;
  el.innerHTML = html;
}

function moveCard(m) {
  const back = `<button class="btn ghost" data-act="si-mv-close">${t("si.back")}</button>`, x = m.res && m.res.items[m.i];
  if (m.err) return `<h2>${t("si.mv_failed")}</h2><p>${esc(m.err)}</p><div class="row"><button class="btn primary" data-act="si-mv">${t("si.again")}</button>${back}</div>`;
  if (!m.res) return `<h2>${t("si.mv_t")}</h2>`;
  if (!x) return `<h2>${t("si.mv_t")}</h2><p>${t("si.mv_" + (m.res.why || "none"))}</p>${m.res.why === "none" ? `<p class="small muted">${t("si.mv_adv")}</p>` : ""}<div class="row">${back}</div>`;
  const d = x.dest + ":", c = x.path.slice(0, 2), disk = S.drives.find(v => v.letter === x.dest) || {};
  return `<h2>${t("si.mv_big", { name: base(x.path), size: size(x.size) })}</h2><p class="path">${esc(pp(x.path))}</p>
    <p>${t("si.mv_why_" + x.kind, { n: num(x.days) })} ${t("si.mv_to", { d: disk.label ? `${disk.label} (${d})` : d, free: size(disk.free) })}</p>
    <div class="si-list">${[["check", "mv_1"], ["folder", "mv_2"], ["undo", "mv_3"]].map(([ic, k]) => `<div>${icon(ic)}<span class="grow">${t("si." + k, { c })}</span></div>`).join("")}</div>
    <p class="small muted">${t("si.mv_close")}</p>
    <button class="btn primary si-big" data-act="si-mv-go">${icon("disk")}${t("si.mv_go", { d })}</button>
    <div class="row"><button class="btn" data-act="open" data-path="${esc(x.path)}">${t("si.mv_look")}</button>${m.res.items.length > 1 ? `<button class="btn" data-act="si-mv-next">${t("si.mv_next")}</button>` : ""}${back}</div>`;
}

/* Moved, but the original is still on C: the space comes back only when the person has looked and says so. */
function pendCard(p, i) {
  const v = { name: base(p.src), d: p.target.slice(0, 2), c: p.src.slice(0, 2), size: size(p.size) }, ok = p.target_ok && p.linked;
  return `<div class="card si-pend"><h2>${icon(ok ? "check" : "alert")}${t(ok ? "si.p_t" : "si.p_gt", v)}</h2><p>${t(ok ? "si.p_b" : "si.p_gone", v)}</p>
    <div class="row">${ok ? `<button class="btn primary" data-act="open" data-path="${esc(p.src)}">${t("si.p_open")}</button><button class="btn" data-act="si-p-free" data-i="${i}">${icon("sweep")}${t("si.p_free", v)}</button>` : ""}
    <button class="btn" data-act="si-p-back" data-i="${i}">${icon("undo")}${t("si.p_back")}</button></div>${ok ? `<p class="small muted">${t("si.p_note", v)}</p>` : ""}</div>`;
}

/* Engine messages come as "español / English". */
const oneLang = e => { const m = String(e.message || e).replace(/^\w*Error: /, ""), p = m.split(" / "); return p.length === 2 ? p[S.lang === "es" ? 0 : 1] : m; };
async function loadPending() {
  try { S.si.pend = await api("simple_move_pending"); } catch (e) { console.error(e); }
}

function applyMode() {
  document.body.classList.toggle("simple", S.simple);
  $("#btnMode").textContent = I18N[S.lang].si[S.simple ? "to_adv" : "to_simple"];
  const away = S.simple && !["home", "activity"].includes(S.page);
  $("#simpleBar").classList.toggle("hidden", !away);
  $("#simpleBar").innerHTML = away ? `<span class="grow">${t("si.bar")}</span><button class="btn sm" data-act="nav" data-page="home">${t("si.back")}</button>` : "";
}

async function simpleJob(start, label, done, failed = fail) {
  const s = S.si;
  if (s.busy) return;
  s.busy = true;
  $$("#page-home button").forEach(b => { b.disabled = true; });
  try {
    const res = await runJob(start(), $("#siTask"), label);
    if (res) done(res);
  } catch (e) { failed(e); }
  await loadPending();  // also after a failure or a cancel: show what is really there
  s.busy = false;
  await loadDrives();
}

PAGE_RENDERERS.push(applyMode);
BOOT_HOOKS.push(async () => { await loadPending(); if (S.simple) renderHome(); });
Object.assign(ACTIONS, {
  "si-mode": () => {
    S.simple = !S.simple;
    api("save_settings", { mode: S.simple ? "simple" : "advanced" }).catch(fail);
    S.page = "home";
    renderAll();
    go("home");
  },
  "si-mv": () => {
    if (S.si.busy) return;
    S.si.move = {};
    renderHome();
    $(".main").scrollTop = 0;
    return simpleJob(() => api("simple_move_find"), t("si.mv_finding"), res => { S.si.move = { res, i: 0 }; }, e => { S.si.move = { err: oneLang(e) }; })
      .then(() => { if (S.si.move && !S.si.move.res && !S.si.move.err) { S.si.move = null; renderHome(); } });  // cancelled
  },
  "si-mv-next": () => { const m = S.si.move; m.i = (m.i + 1) % m.res.items.length; renderHome(); },
  "si-mv-close": () => { S.si.move = null; renderHome(); },
  "si-mv-go": () => {
    const m = S.si.move, x = m.res.items[m.i];
    return simpleJob(() => api("simple_move_run", x.path), t("si.mv_moving"), () => { S.si.move = null; }, e => { S.si.move = { err: oneLang(e) }; })
      .then(() => { $(".main").scrollTop = 0; });
  },
  "si-p-free": async el => {
    const p = S.si.pend[+el.dataset.i], v = { name: base(p.src), d: p.target.slice(0, 2), c: p.src.slice(0, 2) };
    if (S.si.busy || !await modal({ title: t("si.p_ft", v), body: `<p>${t("si.p_fb", v)}</p>`, ok: t("si.p_free", { size: size(p.size) }), okClass: "danger" })) return;
    return simpleJob(() => api("move_free", p.src), t("si.p_freeing"), res => {
      toast(t("si.done", { size: size(res.freed) }));
      if (res.leftover) toast(t("si.p_left", { path: res.leftover }), true);
    }, e => toast(oneLang(e), true));
  },
  "si-p-back": el => {
    const p = S.si.pend[+el.dataset.i];
    return simpleJob(() => api("move_restore", p.src), t("si.p_backing"), res => {
      toast(t("si.p_backed", { name: base(p.src), c: p.src.slice(0, 2) }));
      if (res.copy_missing) toast(t("mv.copy_missing", { target: p.target }), true);
      if (res.old) toast(t("mv.old_left", { path: res.old }), true);
    }, e => toast(oneLang(e), true));
  },
  "si-scan": () => simpleJob(() => api("simple_scan"), t("si.scanning"), res => { S.si.res = res; S.si.report = null; }),
  "si-clean": () => simpleJob(() => api("simple_run", S.si.res.items.map(i => i.id)), t("si.cleaning"), rep => { S.si.report = rep; S.si.res = null; }),
});
