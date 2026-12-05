"use strict";
/* "Background" card on the Automatic page: tray icon, start with Windows, monitor notifications. */

Object.assign(I18N.es, { bg: {
  title: "En segundo plano", sub: "SpaceSweep puede quedarse en el área de notificación (junto al reloj) vigilando tus discos con muy poco consumo, y avisarte cuando algo va mal.",
  tray: "Al cerrar la ventana, seguir en el área de notificación", tray_d: "Para salir de verdad: clic derecho en el icono → Salir.",
  startup: "Iniciar con Windows", startup_d: "Arranca oculto en el área de notificación al entrar a tu sesión. No necesita administrador.",
  usb: "Avisarme de problemas con discos y docks USB", usb_d: "Dock conectado en USB 2, dock que se desconecta y reconecta, y errores nuevos de disco.",
  space: "Avisarme cuando quede poco espacio en {d}", space_d: "Menos de {gb} GB o menos del {pct}% libre. Como máximo un aviso cada 6 horas.",
  test: "Probar aviso", status: "Ahora", browser_only: "Disponible en la app de escritorio (no en el modo navegador).",
  notices: "Últimos avisos", none: "Todavía no hubo avisos.", saved: "Guardado." },
});
Object.assign(I18N.en, { bg: {
  title: "In the background", sub: "SpaceSweep can stay in the notification area (next to the clock) watching your disks with very little overhead, and warn you when something goes wrong.",
  tray: "When the window is closed, keep running in the notification area", tray_d: "To really quit: right-click the icon → Quit.",
  startup: "Start with Windows", startup_d: "Starts hidden in the notification area when you sign in. No administrator needed.",
  usb: "Warn me about USB disk and dock problems", usb_d: "A dock connected at USB 2, a dock that keeps disconnecting, and new disk errors.",
  space: "Warn me when {d} is running out of space", space_d: "Under {gb} GB or under {pct}% free. At most one warning every 6 hours.",
  test: "Test notification", status: "Now", browser_only: "Available in the desktop app (not in browser mode).",
  notices: "Recent notices", none: "No notices yet.", saved: "Saved." },
});

S.bg = null;

function renderBgCard() {
  const box = $("#bgCard");
  if (!box) return;
  const b = S.bg;
  if (!b) { box.innerHTML = ""; return; }
  const s = b.settings, d = ((S.drives || []).find(x => x.system) || { letter: "C" }).letter + ":";
  const sw = (id, on, label, desc) => `<div class="row" style="margin:10px 0"><div class="grow"><b>${label}</b><div class="small muted">${desc}</div></div>
    <label class="switch"><input type="checkbox" id="${id}" ${on ? "checked" : ""}><span></span></label></div>`;
  box.innerHTML = `<div class="card"><div class="row"><h2 class="grow">${icon("moon")}${t("bg.title")}</h2>
      ${b.running ? `<button class="btn sm" data-act="bg-test">${t("bg.test")}</button>` : ""}</div>
    <p class="lead">${t("bg.sub")}</p>
    ${b.running ? "" : `<div class="note warn">${icon("infoc")}<div>${t("bg.browser_only")}</div></div>`}
    ${sw("bgTray", s.tray, t("bg.tray"), t("bg.tray_d"))}
    ${sw("bgStartup", s.startup, t("bg.startup"), t("bg.startup_d"))}
    ${sw("bgUsb", s.notify_usb, t("bg.usb"), t("bg.usb_d"))}
    ${sw("bgSpace", s.notify_space, t("bg.space", { d }), t("bg.space_d", { gb: s.space_gb, pct: s.space_percent }))}
    ${b.status ? `<p class="small muted">${t("bg.status")}: ${esc(b.status)}</p>` : ""}
    <h3 style="margin:14px 0 6px">${t("bg.notices")}</h3>
    ${b.notices.length ? `<div class="tbl-wrap"><table><tbody>${b.notices.map(n => `<tr><td class="small muted" style="white-space:nowrap">${new Date(n.time * 1000).toLocaleString(S.lang === "es" ? "es-PR" : "en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })}</td>
      <td><b>${esc(n.title)}</b><div class="small muted">${esc(n.body)}</div></td></tr>`).join("")}</tbody></table></div>`
      : `<p class="muted small">${t("bg.none")}</p>`}</div>`;
}

async function bgLoad() {
  try { S.bg = await api("background_get"); } catch (e) { S.bg = null; }
  renderBgCard();
}

const _prevAutoEnterBg = PAGE_ENTER.auto;
PAGE_ENTER.auto = async () => { bgLoad(); if (_prevAutoEnterBg) await _prevAutoEnterBg(); };
CHANGE_HOOKS.push(async el => {
  const key = { bgTray: "tray", bgStartup: "startup", bgUsb: "notify_usb", bgSpace: "notify_space" }[el.id];
  if (!key) return;
  try { S.bg = await api("background_set", { [key]: el.checked }); renderBgCard(); toast(t("bg.saved")); } catch (e) { fail(e); }
});
Object.assign(ACTIONS, { "bg-test": () => api("background_test").catch(fail) });
