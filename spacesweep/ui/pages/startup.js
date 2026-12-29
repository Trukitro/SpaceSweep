"use strict";
/* Startup apps: everything that starts at sign-in (Run keys, Startup folders, Store apps, scheduled tasks, services),
   when each one started, how much memory it uses, and a switch to turn it off the way Windows does. */

Object.assign(I18N.es, { su: {
  nav: "Inicio de Windows", title: "Apps que arrancan con Windows",
  sub: "Todo lo que se abre solo al iniciar sesión, también lo que no sale en el Administrador de tareas (tareas programadas y servicios). Te dice cuántos segundos después de iniciar sesión arrancó cada una y cuánta memoria usa. Apagar una entrada no la borra: se puede volver a encender igual.",
  loading: "Leyendo todo lo que arranca…", open_settings: "Configuración de Windows", open_taskmgr: "Administrador de tareas", open_services: "Servicios",
  s_logon: "Encender → iniciar sesión", s_count: "Apps al inicio", s_ram: "Memoria que ocupan", s_last: "Última en arrancar",
  timeline: "Qué arrancó al iniciar sesión", timeline_d: "Segundos desde que iniciaste sesión hasta que arrancó cada app (medido con la hora de inicio de su proceso). Mientras más tarde y más memoria, más se arrastra el arranque.",
  win_boot: "Windows midió el último arranque: {t} s en total ({m} s hasta el escritorio, {p} s más hasta que se calmó).",
  win_slow: "Windows marcó como lentas al arrancar:",
  list: "Todas las entradas", f_on: "Activas", f_off: "Apagadas", f_all: "Todas", search: "Buscar…",
  k_all: "Todo", k_run: "Registro", k_folder: "Carpeta Inicio", k_packaged: "Tienda", k_task: "Tareas", k_service: "Servicios",
  col_app: "App", col_src: "Desde", col_when: "Arrancó", col_ram: "Memoria", col_impact: "Impacto", col_adv: "Consejo", col_on: "Activa",
  after: "+{s} s", late: "abierta después", not_running: "no está abierta", before_logon: "tras encender",
  imp_high: "Alto", imp_medium: "Medio", imp_low: "Bajo", imp_none: "—",
  adv_keep: "Déjala", adv_optional: "Tú decides", adv_off: "Se puede apagar",
  admin: "Pide permiso de administrador", locked: "Protege tu PC: no se apaga desde aquí", policy: "La controla una directiva",
  procs: "{n} procesos", proc1: "1 proceso", cpu: "{s} s de CPU",
  off_ok: "{name} ya no arrancará en el próximo inicio de sesión.", on_ok: "{name} arrancará en el próximo inicio de sesión.",
  svc_off_ok: "{name} quedó en Manual: ya no arranca solo.", svc_on_ok: "{name} volvió a Automático.",
  cancelled: "Cancelaste el permiso de administrador. No se cambió nada.", failed: "Windows no dejó cambiarlo (código {c}).",
  svc_t: "¿Poner {name} en Manual?", svc_b: "El servicio dejará de arrancar con Windows. Algunos programas lo necesitan para funcionar (VPN, drivers, sincronización): si algo deja de funcionar, vuelve a encenderlo aquí. Windows pedirá permiso de administrador.",
  svc_ok: "Poner en Manual",
  close: "Cerrar ahora", close_t: "¿Cerrar {name} ahora?", close_b: "Se cierran sus procesos ({n}). Si tienes algo sin guardar en esa app, guárdalo antes.",
  closed: "{name} cerrada.",
  why: "¿Por qué algunas no salen en el Administrador de tareas?",
  why_b: "El Administrador de tareas solo muestra el Registro (Run), la carpeta Inicio y las apps de la Tienda. Muchos programas arrancan desde una <b>tarea programada</b> (por ejemplo OneDrive) o un <b>servicio</b> (por ejemplo SQL Server o el servicio de ChatGPT/Codex), y otros se registran con un nombre raro (LM Studio aparece como <code>electron.app.LM Studio</code>). Aquí salen todas. Algunas apps tienen además su propia opción \"Iniciar con Windows\": si una vuelve a encenderse sola, apágala también dentro de la app.",
  history: "Últimos arranques", h_when: "Encendido", h_logon: "Hasta iniciar sesión", h_last: "Última app", h_count: "Apps", h_ram: "Memoria",
  next_logon: "Los cambios se aplican en el próximo inicio de sesión. Lo que ya está abierto sigue abierto." },
});
Object.assign(I18N.en, { su: {
  nav: "Startup apps", title: "Apps that start with Windows",
  sub: "Everything that opens by itself when you sign in, including what Task Manager doesn't show (scheduled tasks and services). Shows how many seconds after sign-in each one started and how much memory it uses. Turning an entry off doesn't delete it: you can turn it back on exactly as it was.",
  loading: "Reading everything that starts…", open_settings: "Windows Settings", open_taskmgr: "Task Manager", open_services: "Services",
  s_logon: "Power on → sign-in", s_count: "Startup apps", s_ram: "Memory they use", s_last: "Last one to start",
  timeline: "What started at sign-in", timeline_d: "Seconds from sign-in until each app started (from its process start time). The later and the more memory, the more it drags the start-up.",
  win_boot: "Windows measured the last boot: {t} s in total ({m} s to the desktop, {p} s more until it settled).",
  win_slow: "Windows flagged as slow at start-up:",
  list: "All entries", f_on: "On", f_off: "Off", f_all: "All", search: "Search…",
  k_all: "All", k_run: "Registry", k_folder: "Startup folder", k_packaged: "Store", k_task: "Tasks", k_service: "Services",
  col_app: "App", col_src: "From", col_when: "Started", col_ram: "Memory", col_impact: "Impact", col_adv: "Advice", col_on: "On",
  after: "+{s} s", late: "opened later", not_running: "not open", before_logon: "after power-on",
  imp_high: "High", imp_medium: "Medium", imp_low: "Low", imp_none: "—",
  adv_keep: "Keep it", adv_optional: "Your call", adv_off: "Safe to turn off",
  admin: "Asks for administrator permission", locked: "Protects your PC: can't be turned off here", policy: "Controlled by a policy",
  procs: "{n} processes", proc1: "1 process", cpu: "{s} s of CPU",
  off_ok: "{name} won't start at the next sign-in.", on_ok: "{name} will start at the next sign-in.",
  svc_off_ok: "{name} is now Manual: it no longer starts by itself.", svc_on_ok: "{name} is back to Automatic.",
  cancelled: "You cancelled the administrator prompt. Nothing changed.", failed: "Windows didn't allow the change (code {c}).",
  svc_t: "Set {name} to Manual?", svc_b: "The service will stop starting with Windows. Some programs need it to work (VPN, drivers, sync): if something stops working, turn it back on here. Windows will ask for administrator permission.",
  svc_ok: "Set to Manual",
  close: "Close now", close_t: "Close {name} now?", close_b: "Its processes ({n}) are closed. Save anything open in that app first.",
  closed: "{name} closed.",
  why: "Why are some missing from Task Manager?",
  why_b: "Task Manager only shows the registry (Run), the Startup folder and Store apps. Many programs start from a <b>scheduled task</b> (OneDrive, for example) or a <b>service</b> (SQL Server, or the ChatGPT/Codex service), and some register under odd names (LM Studio shows up as <code>electron.app.LM Studio</code>). They're all here. Some apps also have their own \"Start with Windows\" option: if one turns itself back on, turn it off inside the app too.",
  history: "Recent boots", h_when: "Powered on", h_logon: "To sign-in", h_last: "Last app", h_count: "Apps", h_ram: "Memory",
  next_logon: "Changes apply at the next sign-in. What's already open stays open." },
});

S.su = { res: null, filter: "on", kind: "all", q: "" };
const SU_IMPACT = { high: "b-danger", medium: "b-warn", low: "b-safe", none: "b-muted" };
const SU_ADV = { keep: "b-info", optional: "b-muted", off: "b-safe" };
const suSecs = s => (s >= 100 ? Math.round(s) : Math.round(s * 10) / 10).toLocaleString(S.lang === "es" ? "es-PR" : "en-US");
const suWhen = sec => new Date(sec * 1000).toLocaleString(S.lang === "es" ? "es-PR" : "en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
const suStarted = it => it.enabled && it.delay != null && !it.late && it.kind !== "service";

function renderStartup() {
  $("#page-startup").innerHTML = head(t("su.title"), t("su.sub")) +
    `<div class="card"><div class="row"><button class="btn primary" data-act="su-scan">${icon("power")}${S.su.res ? t("common.reanalyze") : t("common.analyze")}</button>
      <button class="btn" data-act="tool" data-tool="startupapps">${icon("open")}${t("su.open_settings")}</button>
      <button class="btn" data-act="tool" data-tool="taskmgr">${icon("open")}${t("su.open_taskmgr")}</button>
      <button class="btn" data-act="tool" data-tool="services">${icon("open")}${t("su.open_services")}</button></div></div>
     <div class="task hidden" id="suTask"></div><div id="suBody"></div>`;
  renderStartupBody();
}

function suStats(r) {
  const started = r.items.filter(suStarted);
  const last = started.reduce((a, it) => (!a || it.delay > a.delay ? it : a), null);
  return `<div class="stats">${stat(t("su.s_logon"), r.logon_after_boot != null ? suSecs(r.logon_after_boot) + " s" : "—", "", "clock")}
    ${stat(t("su.s_count"), num(r.items.filter(it => it.enabled && it.kind !== "service").length), "", "power")}
    ${stat(t("su.s_ram"), size(started.reduce((a, it) => a + it.ram, 0)), "accent", "chip")}
    ${stat(t("su.s_last"), last ? `+${suSecs(last.delay)} s <span class="small muted">${esc(last.name)}</span>` : "—", "", "history")}</div>`;
}

function suTimeline(r) {
  const rows = r.items.filter(suStarted).sort((a, b) => a.delay - b.delay);
  if (!rows.length) return "";
  const max = Math.max(...rows.map(it => it.delay), 1);
  let html = `<div class="card"><h2>${icon("clock")}${t("su.timeline")}</h2><p class="lead">${t("su.timeline_d")}</p>`;
  const perf = (r.perf || [])[0];
  if (perf) html += `<div class="note">${icon("infoc")}<div>${t("su.win_boot", { t: suSecs(perf.boot / 1000), m: suSecs(perf.main / 1000), p: suSecs(perf.post / 1000) })}</div></div>`;
  if ((r.slow || []).length) {
    const names = [...new Set(r.slow.map(s => s.name || base(s.file || "")).filter(Boolean))].slice(0, 8);
    html += `<div class="note warn">${icon("alert")}<div>${t("su.win_slow")} ${names.map(esc).join(", ")}</div></div>`;
  }
  html += rows.map(it => `<div class="lrow" style="display:grid;grid-template-columns:minmax(140px,220px) 1fr 150px;gap:12px;align-items:center;padding:5px 0">
      <span class="ellipsis" title="${esc(it.command)}"><b>${esc(it.name)}</b></span>
      <div class="bar ${it.impact === "high" ? "low" : it.impact === "medium" ? "mid" : ""}"><i style="width:${Math.max(2, it.delay / max * 100)}%"></i></div>
      <span class="small muted">+${suSecs(it.delay)} s · ${size(it.ram)}</span></div>`).join("");
  return html + `</div>`;
}

function suWhenCell(it) {
  if (!it.running) return `<span class="muted small">${t("su.not_running")}</span>`;
  if (it.delay == null) return `<span class="muted small">${t("su.late")}</span>`;
  if (it.late) return `<span class="muted small">${t("su.late")}</span>`;
  return `<b>${t("su.after", { s: suSecs(it.delay) })}</b>${it.kind === "service" ? `<span class="small muted"> ${t("su.before_logon")}</span>` : ""}`;
}

function suRow(it, i) {
  const why = it.locked ? t("su.locked") : it.policy ? t("su.policy") : "";
  const adminMark = it.needs_admin && !it.admin_ok && it.can_toggle ? ` <span title="${esc(t("su.admin"))}">${icon("shield")}</span>` : "";
  const sub = [it.publisher, it.description && it.description !== it.name ? it.description : ""].filter(Boolean).map(esc).join(" · ");
  const canClose = it.running && it.kind !== "service" && it.exe && !/\\windows\\/i.test(it.exe);
  return `<tr><td class="what"><b>${esc(it.name)}</b>${sub ? `<span>${sub}</span>` : ""}
      ${it.note ? `<span class="small" style="display:block;margin-top:3px">${L(it.note)}</span>` : ""}
      <span class="mono small muted ellipsis" style="display:block;max-width:340px" title="${esc(it.command)}">${esc(it.command)}</span></td>
    <td class="small"><span class="badge b-muted">${t("su.k_" + it.kind)}</span><br><span class="muted">${esc(it.scope === "all" ? "PC" : "👤")}</span></td>
    <td class="small">${suWhenCell(it)}</td>
    <td class="num">${it.running ? size(it.ram) : "—"}${it.running ? `<br><span class="small muted">${(it.processes === 1 ? t("su.proc1") : t("su.procs", { n: it.processes }))}</span>` : ""}</td>
    <td><span class="badge ${SU_IMPACT[it.impact]}">${t("su.imp_" + it.impact)}</span>${it.running ? `<br><span class="small muted">${t("su.cpu", { s: suSecs(it.cpu) })}</span>` : ""}</td>
    <td>${it.advice ? `<span class="badge ${SU_ADV[it.advice]}">${t("su.adv_" + it.advice)}</span>` : ""}</td>
    <td><label class="switch" title="${esc(why)}"><input type="checkbox" data-su="${i}" ${it.enabled ? "checked" : ""} ${it.can_toggle ? "" : "disabled"}><span></span></label>${adminMark}</td>
    <td class="act">${it.exists ? openBtn(it.exe) : ""}${canClose ? `<button class="btn sm" data-act="su-close" data-i="${i}">${t("su.close")}</button>` : ""}</td></tr>`;
}

function renderStartupBody() {
  const g = S.su, el = $("#suBody");
  if (!el) return;
  if (!g.res) { el.innerHTML = `<div class="card">${empty(t("su.sub"), "power")}</div>`; return; }
  const r = g.res, items = r.items;
  const q = g.q.toLowerCase();
  const byFilter = items.filter(it => g.filter === "all" || (g.filter === "on") === it.enabled);
  const kinds = ["all", "run", "folder", "packaged", "task", "service"];
  const list = byFilter.map((it, i) => [it, items.indexOf(it)]).filter(([it]) => (g.kind === "all" || it.kind === g.kind) &&
    (!q || (it.name + " " + it.command + " " + (it.publisher || "")).toLowerCase().includes(q)));
  let html = suStats(r) + suTimeline(r);
  html += `<div class="card"><div class="row" style="margin-bottom:10px"><h2 class="grow">${icon("power")}${t("su.list")} <span class="muted small">(${num(list.length)})</span></h2>
      <div class="seg">${["on", "off", "all"].map(f => `<button class="${g.filter === f ? "on" : ""}" data-act="su-filter" data-f="${f}">${t("su.f_" + f)}</button>`).join("")}</div>
      <input type="text" id="suSearch" placeholder="${esc(I18N[S.lang].su.search)}" value="${esc(g.q)}" style="width:200px"></div>
    <div class="row" style="margin-bottom:12px;flex-wrap:wrap">${kinds.map(k => `<button class="chip ${g.kind === k ? "on" : ""}" data-act="su-kind" data-k="${k}">${t("su.k_" + k)}
      <span class="muted small">${num(k === "all" ? byFilter.length : byFilter.filter(it => it.kind === k).length)}</span></button>`).join("")}</div>
    <div class="note">${icon("infoc")}<div>${t("su.next_logon")}</div></div>
    <div class="tbl-wrap"><table><thead><tr><th>${t("su.col_app")}</th><th>${t("su.col_src")}</th><th>${t("su.col_when")}</th><th class="num">${t("su.col_ram")}</th>
      <th>${t("su.col_impact")}</th><th>${t("su.col_adv")}</th><th>${t("su.col_on")}</th><th></th></tr></thead>
      <tbody>${list.map(([it, i]) => suRow(it, i)).join("")}</tbody></table></div></div>`;
  html += `<div class="card"><h2>${icon("infoc")}${t("su.why")}</h2><p class="lead">${t("su.why_b")}</p></div>`;
  if ((r.history || []).length) {
    html += `<div class="card"><h2>${icon("history")}${t("su.history")}</h2><div class="tbl-wrap"><table><thead><tr><th>${t("su.h_when")}</th>
      <th class="num">${t("su.h_logon")}</th><th>${t("su.h_last")}</th><th class="num">${t("su.h_count")}</th><th class="num">${t("su.h_ram")}</th></tr></thead><tbody>
      ${r.history.map(h => `<tr><td>${suWhen(h.boot)}</td><td class="num">${h.logon_after_boot != null ? suSecs(h.logon_after_boot) + " s" : "—"}</td>
        <td>${h.last != null ? `+${suSecs(h.last)} s · ${esc(h.last_name || "")}` : "—"}</td><td class="num">${num(h.count)}</td><td class="num">${size(h.ram || 0)}</td></tr>`).join("")}
      </tbody></table></div></div>`;
  }
  el.innerHTML = html;
}

async function startupScan() {
  try {
    const res = await runJob(api("startup_scan"), $("#suTask"), t("su.loading"));
    if (res) { S.su.res = res; renderStartup(); }
  } catch (e) { fail(e); }
}

async function startupToggle(el) {
  const it = S.su.res.items[+el.dataset.su];
  if (!it) return;
  const on = el.checked;
  if (it.kind === "service" && !on) {
    const ok = await modal({ title: t("su.svc_t", { name: it.name }), body: `<p>${t("su.svc_b")}</p>`, ok: t("su.svc_ok") });
    if (!ok) { el.checked = true; return; }
  }
  el.disabled = true;
  try {
    const res = await api("startup_set", it.kind, it.ref, on, !!it.delayed, it.name);
    if (res && res.ok) {
      it.enabled = on;
      const key = it.kind === "service" ? (on ? "su.svc_on_ok" : "su.svc_off_ok") : (on ? "su.on_ok" : "su.off_ok");
      toast(t(key, { name: it.name }), false);
      renderStartupBody();
      return;
    }
    el.checked = !on;
    toast(res && res.error === "cancelled" ? t("su.cancelled") : t("su.failed", { c: res ? (res.code ?? res.error) : "?" }), true);
  } catch (e) { el.checked = !on; fail(e); }
  finally { el.disabled = false; }
}

PAGE_RENDERERS.push(renderStartup);
PAGE_ENTER.startup = () => { if (!S.su.res) startupScan(); };
Object.assign(ACTIONS, {
  "su-scan": () => startupScan(),
  "su-filter": el => { S.su.filter = el.dataset.f; renderStartupBody(); },
  "su-kind": el => { S.su.kind = el.dataset.k; renderStartupBody(); },
  "su-close": async el => {
    const it = S.su.res.items[+el.dataset.i];
    if (!it) return;
    const ok = await modal({ title: t("su.close_t", { name: it.name }), body: `<p>${t("su.close_b", { n: it.processes })}</p>`, ok: t("su.close") });
    if (!ok) return;
    try {
      const res = await api("startup_close", it.exe);
      if (res && res.ok) { toast(t("su.closed", { name: it.name }), false); it.running = false; it.ram = 0; it.processes = 0; it.impact = "none"; renderStartupBody(); }
      else toast(t("su.failed", { c: res ? res.error : "?" }), true);
    } catch (e) { fail(e); }
  },
});
CHANGE_HOOKS.push(el => { if (el.dataset && el.dataset.su !== undefined) startupToggle(el); });
document.addEventListener("input", e => {
  if (e.target.id === "suSearch") {
    S.su.q = e.target.value;
    clearTimeout(S.su.timer);
    S.su.timer = setTimeout(() => { const pos = e.target.selectionStart; renderStartupBody(); const f = $("#suSearch"); f.focus(); f.setSelectionRange(pos, pos); }, 200);
  }
});
