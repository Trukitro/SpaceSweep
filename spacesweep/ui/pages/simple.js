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
  bar: "This page belongs to advanced mode.", back: "Back to Home", updated: "SpaceSweep was updated to version {v}." },
});

S.si = { res: null, report: null, busy: false };

function renderSimpleHome() {
  const s = S.si, el = $("#page-home");
  if (s.busy) return;  // a refresh of the drive list must not wipe the progress box
  const d = S.drives.find(x => x.system);
  const free = d && d.total ? d.free / d.total : 1;
  const level = free < 0.1 ? "low" : free < 0.2 ? "mid" : "ok";
  let html = d ? `<div class="si-disk"><h1>${t("si.s_" + level)}</h1><div class="bar ${level === "ok" ? "" : level}"><i style="width:${((1 - free) * 100).toFixed(1)}%"></i></div>
    <p class="muted">${t("si.free_of", { free: size(d.free), total: size(d.total) })}</p></div>` : "";
  html += `<div class="card si-main">`;
  if (s.report) {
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
  html += `<div class="task si-task hidden" id="siTask"></div><p class="small muted si-promise">${icon("shield")}<span>${t("si.promise")}</span></p></div>`;
  const bin = s.res && s.res.bin;
  const more = [bin ? ["trash", "bin", { size: size(bin) }, `data-act="tool" data-tool="recyclebin"`] : null, ["app", "apps", {}, `data-act="tool" data-tool="apps"`]].filter(Boolean);
  html += `<div class="section-title"><h3>${t("si.more")}</h3></div><div class="features">${more.map(([ic, k, vars, attr]) =>
    `<div class="feature si-more">${icon(ic)}<div><b>${t("si." + k)}</b><span>${t(`si.${k}_d`, vars)}</span><button class="btn sm" ${attr}>${t(`si.${k}_b`)}</button></div></div>`).join("")}
    <div class="feature si-more">${icon("folder")}<div><b>${t("si.adv")}</b><span>${t("si.adv_d")}</span><button class="btn sm" data-act="si-mode">${t("si.to_adv")}</button></div></div></div>`;
  el.innerHTML = html;
}

function applyMode() {
  document.body.classList.toggle("simple", S.simple);
  $("#btnMode").textContent = I18N[S.lang].si[S.simple ? "to_adv" : "to_simple"];
  const away = S.simple && !["home", "activity"].includes(S.page);
  $("#simpleBar").classList.toggle("hidden", !away);
  $("#simpleBar").innerHTML = away ? `<span class="grow">${t("si.bar")}</span><button class="btn sm" data-act="nav" data-page="home">${t("si.back")}</button>` : "";
}

async function simpleJob(start, label, done) {
  const s = S.si;
  if (s.busy) return;
  s.busy = true;
  $$("#page-home button").forEach(b => { b.disabled = true; });
  try {
    const res = await runJob(start(), $("#siTask"), label);
    if (res) done(res);
  } catch (e) { fail(e); }
  s.busy = false;
  await loadDrives();
}

PAGE_RENDERERS.push(applyMode);
Object.assign(ACTIONS, {
  "si-mode": () => {
    S.simple = !S.simple;
    api("save_settings", { mode: S.simple ? "simple" : "advanced" }).catch(fail);
    S.page = "home";
    renderAll();
    go("home");
  },
  "si-scan": () => simpleJob(() => api("simple_scan"), t("si.scanning"), res => { S.si.res = res; S.si.report = null; }),
  "si-clean": () => simpleJob(() => api("simple_run", S.si.res.items.map(i => i.id)), t("si.cleaning"), rep => { S.si.report = rep; S.si.res = null; }),
});
