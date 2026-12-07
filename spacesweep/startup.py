"""Startup apps: everything that starts when you sign in, wherever it hides.

Task Manager only shows the Run keys, the Startup folders and Store apps. Many
programs start from a scheduled task or a Windows service instead, so they
never appear there. This module lists all five sources, says when each one
actually started after sign-in (from the process start time), how much memory
and CPU it is using, and turns entries off and on the same way Windows does:

- Run keys / Startup folders: the Explorer ``StartupApproved`` flag (what Task
  Manager writes). The entry itself is kept, so turning it back on is exact and
  an app that rewrites its Run value on every launch does not undo the choice.
- Store apps: the per-user ``State`` of the package's startup task.
- Scheduled tasks: ``schtasks /change /disable``.
- Services: start type Automatic -> Manual (the previous type is remembered).

Changes under HKLM, services and system tasks ask for administrator once.
"""

import base64
import json
import os
import re
import struct
import time
import xml.etree.ElementTree as ET

from . import fsutil, winapi

if winapi.IS_WINDOWS:
    import winreg
    HKCU, HKLM = winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE
else:  # pragma: no cover - tests on other systems only use the pure helpers
    winreg = None
    HKCU, HKLM = "HKCU", "HKLM"

APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"
RUN_KEYS = [  # (hive, key, StartupApproved sub-key, label)
    (HKCU, r"Software\Microsoft\Windows\CurrentVersion\Run", "Run", r"HKCU\…\Run"),
    (HKLM, r"Software\Microsoft\Windows\CurrentVersion\Run", "Run", r"HKLM\…\Run"),
    (HKLM, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", "Run32", r"HKLM\…\WOW6432Node\…\Run"),
]
PACKAGED = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\SystemAppData"
HISTORY_FILE = "startup_history.json"
SETTINGS_KEY = "startup_services"   # service name -> start type before SpaceSweep set it to Manual
ERROR_CANCELLED = 1223
LATE_S = 600            # a process that started 10+ minutes after sign-in was opened by hand (or restarted)
# Services that protect the PC: listed, never switched off from here.
LOCKED_SERVICES = {"windefend", "mdcoresvc", "wdnissvc", "sense", "securityhealthservice", "mpssvc"}

# ---------------------------------------------------------------- what each common entry is
# (patterns matched against the lower-case exe name / entry name, advice, es, en)
# advice: keep = leave it on, optional = depends on you, off = safe to turn off
KNOWN = [
    (("securityhealthsystray",), "keep", "Ícono de Seguridad de Windows junto al reloj. Déjalo.",
     "Windows Security icon next to the clock. Leave it on."),
    (("rtkauduservice", "rtkaudioservice"), "keep", "Servicio de audio Realtek: detecta audífonos/micrófono y aplica tus ajustes de sonido.",
     "Realtek audio service: detects headphones/mic and applies your sound settings."),
    (("onedrive.sync.service",), "optional", "Parte de OneDrive (sincronización y Microsoft Lists). Arranca junto con OneDrive.",
     "Part of OneDrive (sync and Microsoft Lists). Starts together with OneDrive."),
    (("onedrivelauncher", "onedrive startup task"), "optional",
     "Tarea que vuelve a abrir OneDrive al iniciar sesión, además de la entrada del registro. Si apagas OneDrive, apaga las dos.",
     "Task that opens OneDrive again at sign-in, besides the registry entry. To turn OneDrive off, turn off both."),
    (("onedrive",), "optional",
     "OneDrive sincroniza tus archivos. La cuenta personal y la del trabajo usan el mismo OneDrive.exe: si lo apagas aquí, "
     "ninguna sincroniza hasta que abras OneDrive. Para quitar solo una cuenta: OneDrive → Configuración → Cuenta → Desvincular este PC.",
     "OneDrive syncs your files. Personal and work accounts share the same OneDrive.exe: turning it off here stops both until you open "
     "OneDrive. To remove only one account: OneDrive → Settings → Account → Unlink this PC."),
    (("ms-teams", "msteams", "teams"), "off", "Microsoft Teams. Si no lo usas todo el día, apagarlo ahorra varios cientos de MB al iniciar; se abre normal cuando lo necesites.",
     "Microsoft Teams. If you don't use it all day, turning it off saves a few hundred MB at sign-in; it opens normally when you need it."),
    (("lm studio",), "optional",
     "LM Studio con --run-as-service deja el servidor local de modelos corriendo en segundo plano. Apagado, la API local no estará "
     "disponible hasta que abras LM Studio. Si vuelve a aparecer, desactiva también la opción de arranque en los ajustes de LM Studio.",
     "LM Studio with --run-as-service keeps the local model server running in the background. Off, the local API isn't up until you "
     "open LM Studio. If it comes back, also turn off the start-up option in LM Studio's settings."),
    (("docker desktop",), "off", "Docker Desktop arranca WSL y una máquina virtual: varios GB de RAM. Apágalo si no usas contenedores a diario.",
     "Docker Desktop starts WSL and a virtual machine: several GB of RAM. Turn it off if you don't use containers daily."),
    (("steam", "epicgameslauncher", "ealauncher", "eadm", "battle.net", "riotclient", "goggalaxy", "overwolf", "ubisoft", "bluestacks"), "off",
     "Lanzador de juegos: no hace falta al iniciar, se abre cuando lanzas un juego. Solo pierdes las actualizaciones en segundo plano.",
     "Game launcher: not needed at sign-in, it opens when you start a game. You only lose background updates."),
    (("discord",), "off", "Discord. Apágalo si no necesitas estar conectado nada más prender.", "Discord. Turn it off if you don't need to be online right after sign-in."),
    (("spotify",), "off", "Spotify. Se abre al instante cuando lo necesites.", "Spotify. It opens instantly when you need it."),
    (("adobecollabsync", "adobe acrobat synchronizer"), "off", "Sincroniza comentarios de PDFs compartidos en Acrobat. Seguro de apagar.",
     "Syncs comments on shared Acrobat PDFs. Safe to turn off."),
    (("adobearm",), "optional", "Actualizador de Adobe Acrobat.", "Adobe Acrobat updater."),
    (("jusched", "sunjavaupdatesched"), "off", "Buscador de actualizaciones de Java. Seguro de apagar.", "Java update checker. Safe to turn off."),
    (("logilda", "logi_download_assistant", "logitech download assistant", "logi download assistant"), "off",
     "Busca actualizaciones de Logitech. Seguro de apagar.", "Looks for Logitech updates. Safe to turn off."),
    (("lghub",), "optional", "Logitech G HUB: déjalo si quieres que tus perfiles de mouse/teclado se apliquen al iniciar.",
     "Logitech G HUB: keep it if you want your mouse/keyboard profiles applied at sign-in."),
    (("logitune",), "optional", "Logi Tune (audífonos/cámaras Logitech).", "Logi Tune (Logitech headsets/cameras)."),
    (("vgtray", "riot vanguard"), "keep", "Riot Vanguard (anti-trampas). Si lo apagas, los juegos de Riot pedirán reiniciar.",
     "Riot Vanguard (anti-cheat). If it's off, Riot games ask you to restart."),
    (("e_yatizee", "epltarget"), "optional", "Monitor de estado de la impresora Epson (tinta, errores). Si no imprimes seguido, se puede apagar.",
     "Epson printer status monitor (ink, errors). Safe to turn off if you rarely print."),
    (("eeventmanager",), "optional", "Epson Event Manager: botones del escáner.", "Epson Event Manager: scanner buttons."),
    (("codex-windows-sandbox-service", "codexsandboxservice"), "optional",
     "Servicio de la app ChatGPT/Codex para ejecutar comandos aislados. En Manual no arranca solo; si Codex deja de poder ejecutar comandos, vuelve a Automático.",
     "ChatGPT/Codex service that runs sandboxed commands. On Manual it won't start by itself; if Codex can't run commands, switch it back to Automatic."),
    (("codexbar", "openai.codex"), "off", "Codex / ChatGPT. No necesita arrancar con Windows.", "Codex / ChatGPT. Doesn't need to start with Windows."),
    (("cowork-svc", "coworkvmservice"), "optional",
     "Servicio de Claude para Cowork. En Manual no arranca solo; si Cowork deja de funcionar, vuelve a Automático.",
     "Claude service for Cowork. On Manual it won't start by itself; if Cowork stops working, switch it back to Automatic."),
    (("claudestartup",), "optional", "Abre Claude al iniciar sesión.", "Opens Claude at sign-in."),
    (("nvidia broadcast",), "optional", "NVIDIA Broadcast: necesario solo si usas sus efectos de micrófono/cámara desde que prendes.",
     "NVIDIA Broadcast: only needed if you use its mic/camera effects right away."),
    (("omniverse",), "off", "Lanzador de NVIDIA Omniverse. Seguro de apagar.", "NVIDIA Omniverse launcher. Safe to turn off."),
    (("iriunwebcam", "iriun webcam"), "off", "Iriun Webcam (usar el teléfono como cámara). Ábrelo cuando lo uses.", "Iriun Webcam (phone as camera). Open it when you use it."),
    (("streamdeck", "stream deck", "elgatoaudiocontrol", "volume controller"), "optional", "Elgato Stream Deck: necesario para que los botones funcionen.",
     "Elgato Stream Deck: needed for the buttons to work."),
    (("microsoftedgeautolaunch",), "off", "Precarga Edge al iniciar sesión.", "Preloads Edge at sign-in."),
    (("sqlservr", "mssqlserver", "sqltelemetry", "sqlceip", "sqlwriter"), "optional",
     "SQL Server ocupa RAM aunque no lo uses. Si solo lo usas a veces, ponlo en Manual y arráncalo cuando lo necesites.",
     "SQL Server uses RAM even when idle. If you only use it sometimes, set it to Manual and start it when needed."),
    (("officeclicktorun", "clicktorunsvc"), "keep", "Necesario para que Office funcione y se actualice.", "Needed for Office to run and update."),
    (("gamingservices", "xboxservice", "gameinputredist"), "keep", "Necesario para juegos de Xbox / Game Pass.", "Needed for Xbox / Game Pass games."),
    (("wslservice",), "keep", "Necesario para WSL y Docker.", "Needed for WSL and Docker."),
    (("nvcontainer", "intelgraphicssoftware", "igfx"), "keep", "Parte del driver de gráficos.", "Part of the graphics driver."),
    (("updater", "edgeupdate", "braveupdate", "googleupdate"), "keep", "Actualizador: casi siempre detenido, arranca solo para buscar actualizaciones.",
     "Updater: almost always stopped, it only starts to look for updates."),
    (("fortitray", "fa_scheduler", "forticlient"), "keep", "FortiClient VPN. Necesario para la VPN del trabajo.", "FortiClient VPN. Needed for the work VPN."),
    (("tailscale",), "optional", "Tailscale VPN.", "Tailscale VPN."),
    (("openrgb", "signalrgb"), "optional", "Control de luces RGB: sin él, las luces quedan en su modo por defecto.", "RGB lighting control: without it lights stay on their default mode."),
    (("msmpeng", "windefend", "mdcoresvc", "mpdefendercoreservice"), "keep", "Antivirus de Windows. No se puede apagar desde aquí.", "Windows antivirus. Can't be turned off from here."),
    (("mspcmanagerservice", "windowsmasterui"), "optional", "Microsoft PC Manager.", "Microsoft PC Manager."),
    (("spacesweep",), "optional", "SpaceSweep en la bandeja (avisos de disco y USB).", "SpaceSweep in the tray (disk and USB alerts)."),
]


def known(*names):
    """First KNOWN entry whose pattern appears in any of the given names -> (advice, note) or (None, None)."""
    hay = [str(n or "").lower() for n in names if n]
    for pats, advice, es, en in KNOWN:
        for p in pats:
            if any(p in h for h in hay):
                return advice, {"es": es, "en": en}
    return None, None


# ---------------------------------------------------------------- pure helpers (tested)

def exe_from_command(cmd, exists=os.path.isfile):
    """The program a Run-key command line starts: quoted path, or the longest unquoted prefix that exists."""
    cmd = os.path.expandvars((cmd or "").strip())
    if not cmd:
        return ""
    if cmd.startswith('"'):
        end = cmd.find('"', 1)
        return cmd[1:end] if end > 0 else cmd[1:]
    parts = cmd.split(" ")
    for n in range(len(parts), 0, -1):
        cand = " ".join(parts[:n])
        if exists(cand) or (not cand.lower().endswith(".exe") and exists(cand + ".exe")):
            return cand if exists(cand) else cand + ".exe"
    m = re.match(r"(.+?\.(exe|com|bat|cmd|dll))\b", cmd, re.I)
    return m.group(1) if m else parts[0]


def approved_state(raw):
    """StartupApproved value -> (enabled, disabled_at epoch or None). A missing value means enabled."""
    if not raw:
        return True, None
    if raw[0] & 1 == 0:
        return True, None
    when = None
    if len(raw) >= 12:
        ft = struct.unpack("<Q", bytes(raw[4:12]))[0]
        if ft:
            when = ft / 10_000_000 - 11_644_473_600
    return False, when


def approved_value(enabled, now=None):
    """Bytes Explorer/Task Manager write: 02 00 00 00 + zeros when on, 03 00 00 00 + FILETIME when off."""
    if enabled:
        return bytes([2]) + bytes(11)
    ft = int(((now if now is not None else time.time()) + 11_644_473_600) * 10_000_000)
    return bytes([3, 0, 0, 0]) + struct.pack("<Q", ft)


def packaged_enabled(state):
    """Startup task State: 0 off (default), 1 off by user, 2 on, 3 off by policy, 4 on by policy."""
    return state in (2, 4)


def pretty_package(family):
    """'OpenAI.Codex_2p2nqsd0c76g0' -> 'Codex', 'MSTeams_8wekyb3d8bbwe' -> 'MSTeams'."""
    name = family.split("_", 1)[0]
    parts = [p for p in name.split(".") if p and not re.fullmatch(r"\d+[A-Za-z0-9-]*", p)]
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", parts[-1]) if parts else name


def impact(ram, cpu, running):
    """Rough Task-Manager-like impact from memory (bytes) and CPU seconds used so far."""
    if not running:
        return "none"
    if ram >= 400 * 2**20 or cpu >= 20:
        return "high"
    if ram >= 120 * 2**20 or cpu >= 5:
        return "medium"
    return "low"


# Generic hosts: a process with this image says nothing about which entry started it.
HOSTS = {"rundll32.exe", "cmd.exe", "powershell.exe", "pwsh.exe", "wscript.exe", "cscript.exe", "python.exe", "pythonw.exe",
         "conhost.exe", "explorer.exe", "svchost.exe", "msiexec.exe", "javaw.exe", "java.exe", "nssm.exe"}


def launched_exe(cmd, exe):
    """Squirrel-style launchers (Update.exe --processStart Discord.exe) start another exe from the same folder tree."""
    m = re.search(r"--processStart(?:AndWait)?\s+\"?([^\"\s]+)", cmd or "", re.I)
    return (os.path.dirname(exe), m.group(1).lower()) if m and exe else None


def match_processes(exe, procs, cmd=""):
    """Processes whose image path is this exe (case-insensitive), or the exe a launcher starts."""
    if not exe or os.path.basename(exe).lower() in HOSTS:
        return []
    key = _norm(exe)
    out = [p for p in procs if p.get("path") and _norm(p["path"]) == key]
    alt = launched_exe(cmd, exe)
    if alt:
        root = _norm(alt[0]) + os.sep
        out += [p for p in procs if p.get("path") and _norm(p["path"]).startswith(root)
                and os.path.basename(p["path"]).lower() == alt[1]]
    return out


def timing(matched, logon, boot, service=False):
    """Earliest start of the matched processes, as seconds after sign-in (after boot for services)."""
    starts = [p["start"] for p in matched if p.get("start")]
    if not starts:
        return None, False
    first = min(starts)
    ref = boot if service or first < logon else logon
    delay = max(0.0, first - ref)
    return round(delay, 1), delay > LATE_S


# ---------------------------------------------------------------- reading

def _reg_values(hive, key):
    out = []
    try:
        with winreg.OpenKey(hive, key, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            i = 0
            while True:
                try:
                    name, value, _ = winreg.EnumValue(k, i)
                except OSError:
                    break
                out.append((name, value))
                i += 1
    except OSError:
        pass
    return out


def _approved_map(hive, sub):
    return {name.lower(): value for name, value in _reg_values(hive, APPROVED + "\\" + sub) if isinstance(value, (bytes, bytearray))}


def _run_entries():
    items = []
    for hive, key, sub, label in RUN_KEYS:
        approved = _approved_map(hive, sub)
        for name, cmd in _reg_values(hive, key):
            if not isinstance(cmd, str) or not name:
                continue
            enabled, when = approved_state(approved.get(name.lower()))
            items.append({"kind": "run", "name": name, "command": cmd, "exe": exe_from_command(cmd), "enabled": enabled,
                          "disabled_at": when, "scope": "user" if hive == HKCU else "all", "location": label,
                          "ref": {"hive": "HKCU" if hive == HKCU else "HKLM", "sub": sub, "name": name}})
    return items


def _startup_folders():
    folders = [(os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"), HKCU, "user"),
               (os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), r"Microsoft\Windows\Start Menu\Programs\Startup"), HKLM, "all")]
    items = []
    for folder, hive, scope in folders:
        if not os.path.isdir(folder):
            continue
        approved = _approved_map(hive, "StartupFolder")
        for fn in sorted(os.listdir(folder)):
            if fn.lower() == "desktop.ini":
                continue
            path = os.path.join(folder, fn)
            enabled, when = approved_state(approved.get(fn.lower()))
            items.append({"kind": "folder", "name": os.path.splitext(fn)[0], "command": path, "exe": path, "enabled": enabled,
                          "disabled_at": when, "scope": scope, "location": folder,
                          "ref": {"hive": "HKCU" if hive == HKCU else "HKLM", "sub": "StartupFolder", "name": fn}})
    return items


def _manifest_tasks(install):
    """{TaskId: (exe, display name)} from the package's AppxManifest.xml."""
    out = {}
    try:
        root = ET.parse(os.path.join(install, "AppxManifest.xml")).getroot()
    except (OSError, ET.ParseError):
        return out, None
    pkg_name = None
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag == "DisplayName" and pkg_name is None and el.text and not el.text.startswith("ms-resource"):
            pkg_name = el.text.strip()
        if tag == "Extension" and el.get("Category") == "windows.startupTask":
            exe = el.get("Executable") or ""
            for st in el:
                if st.tag.split("}")[-1] == "StartupTask":
                    dn = st.get("DisplayName") or ""
                    out[st.get("TaskId")] = (os.path.join(install, exe) if exe else "", "" if dn.startswith("ms-resource") else dn)
    return out, pkg_name


def _packaged(installs):
    items = []
    try:
        root = winreg.OpenKey(HKCU, PACKAGED)
    except OSError:
        return items
    with root:
        i = 0
        while True:
            try:
                family = winreg.EnumKey(root, i)
            except OSError:
                break
            i += 1
            try:
                pk = winreg.OpenKey(root, family)
            except OSError:
                continue
            with pk:
                j = 0
                while True:
                    try:
                        task = winreg.EnumKey(pk, j)
                    except OSError:
                        break
                    j += 1
                    try:
                        with winreg.OpenKey(pk, task) as tk:
                            state = winreg.QueryValueEx(tk, "State")[0]
                    except OSError:
                        continue
                    install = installs.get(family.lower())
                    tasks, pkg_name = _manifest_tasks(install) if install else ({}, None)
                    exe, dn = tasks.get(task, ("", ""))
                    items.append({"kind": "packaged", "name": dn or pkg_name or pretty_package(family), "command": f"{family}!{task}",
                                  "exe": exe, "enabled": packaged_enabled(state), "disabled_at": None, "scope": "user",
                                  "location": "Microsoft Store", "policy": state in (3, 4),
                                  "ref": {"family": family, "task": task}})
    return items


GATHER = r"""
$ErrorActionPreference = 'SilentlyContinue'
$in = ConvertFrom-Json ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__IN__')))
$os = Get-CimInstance Win32_OperatingSystem
$sess = [Diagnostics.Process]::GetCurrentProcess().SessionId
$procs = @(Get-CimInstance Win32_Process | ForEach-Object {
  [pscustomobject]@{ pid = [int]$_.ProcessId; path = $_.ExecutablePath; session = [int]$_.SessionId;
    start = $(if ($_.CreationDate) { [double](([DateTimeOffset]$_.CreationDate).ToUnixTimeMilliseconds() / 1000) } else { $null });
    ram = [int64]$_.WorkingSetSize; cpu = [double](([int64]$_.KernelModeTime + [int64]$_.UserModeTime) / 1e7) } })
$sh = New-Object -ComObject WScript.Shell
$lnk = @{}
foreach ($p in $in.lnk) { $l = $sh.CreateShortcut($p); $lnk[$p] = @($l.TargetPath, $l.Arguments) }
$tasks = @(Get-ScheduledTask | Where-Object { $_.TaskPath -notlike '\Microsoft\*' } | ForEach-Object {
  $t = $_; $trg = @($t.Triggers | ForEach-Object { $_.CimClass.CimClassName })
  if (($trg -join ',') -match 'Logon|Boot') {
    $a = @($t.Actions)[0]
    [pscustomobject]@{ path = $t.TaskPath; name = $t.TaskName; state = "$($t.State)"; exe = $a.Execute; args = $a.Arguments;
      author = $t.Author; user = $t.Principal.UserId; boot = (($trg -join ',') -match 'Boot');
      delay = (@($t.Triggers | ForEach-Object { $_.Delay }) -join '') } } })
$svcs = @(Get-CimInstance Win32_Service | ForEach-Object {
  [pscustomobject]@{ name = $_.Name; display = $_.DisplayName; mode = $_.StartMode; state = $_.State; path = $_.PathName;
    pid = [int]$_.ProcessId; delayed = [bool]$_.DelayedAutoStart; desc = $_.Description } })
$perf = @()
$perf += @(Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-Diagnostics-Performance/Operational'; Id=100} -MaxEvents 5 | ForEach-Object {
  $x = [xml]$_.ToXml(); $d = @{}; $x.Event.EventData.Data | ForEach-Object { $d[$_.Name] = $_.'#text' }
  [pscustomobject]@{ when = ([DateTimeOffset]$_.TimeCreated).ToUnixTimeSeconds(); boot = [int]$d.BootTime; main = [int]$d.MainPathBootTime; post = [int]$d.BootPostBootTime } })
$slow = @(Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-Diagnostics-Performance/Operational'; Id=101,102,103,106,109} -MaxEvents 40 | ForEach-Object {
  $x = [xml]$_.ToXml(); $d = @{}; $x.Event.EventData.Data | ForEach-Object { $d[$_.Name] = $_.'#text' }
  [pscustomobject]@{ when = ([DateTimeOffset]$_.TimeCreated).ToUnixTimeSeconds(); name = $d.FriendlyName; file = $d.Name; total = [int]$d.TotalTime; degradation = [int]$d.DegradationTime } })
$paths = @($in.exes) + @($tasks | ForEach-Object { [Environment]::ExpandEnvironmentVariables($_.exe) }) + @($lnk.Values | ForEach-Object { $_[0] })
$vi = @{}
foreach ($p in ($paths | Where-Object { $_ } | Sort-Object -Unique)) {
  if (Test-Path -LiteralPath $p -PathType Leaf) { $v = (Get-Item -LiteralPath $p).VersionInfo; $vi[$p.ToLower()] = @($v.CompanyName, $v.FileDescription) } }
$apps = @{}
Get-AppxPackage | ForEach-Object { $apps[$_.PackageFamilyName.ToLower()] = $_.InstallLocation }
[pscustomobject]@{ boot = ([DateTimeOffset]$os.LastBootUpTime).ToUnixTimeSeconds(); session = $sess; procs = $procs; lnk = $lnk; tasks = $tasks;
  services = $svcs; perf = $perf; slow = $slow; vi = $vi; apps = $apps } | ConvertTo-Json -Depth 5 -Compress
"""


def _ps_json(script, timeout=120):
    rc, out = winapi.run_hidden(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=timeout)
    start = out.find("{")
    if start < 0:
        raise OSError("PowerShell: " + out.strip()[:300])
    return json.loads(out[start:])


def _gather(lnks, exes):
    payload = base64.b64encode(json.dumps({"lnk": lnks, "exes": exes}).encode("utf-8")).decode("ascii")
    return _ps_json(GATHER.replace("__IN__", payload))


def _windows_path(path):
    win = os.path.normcase(os.environ.get("SystemRoot", r"C:\Windows"))
    return os.path.normcase(path or "").startswith(win + os.sep)


def _service_exe(path_name):
    return exe_from_command(path_name or "")


def _norm(p):
    return os.path.normcase(os.path.normpath(p)) if p else ""


def scan(job=None):
    if not winapi.IS_WINDOWS:
        return {"items": [], "boot": None, "logon": None}
    if job:
        job.update(progress=-1, message="registry")
    items = _run_entries() + _startup_folders()
    lnks = [it["exe"] for it in items if it["kind"] == "folder" and it["exe"].lower().endswith(".lnk")]
    if job:
        job.update(message="processes")
    data = _gather(lnks, [it["exe"] for it in items if it["exe"]])
    installs = {k: v for k, v in (data.get("apps") or {}).items() if v}
    items += _packaged(installs)

    remembered = fsutil.load_json("settings.json", {}).get(SETTINGS_KEY, {})
    for t in data.get("tasks") or []:
        exe = os.path.expandvars(t.get("exe") or "").strip('"')
        full = (t.get("path") or "\\") + (t.get("name") or "")
        items.append({"kind": "task", "name": t.get("name") or full, "command": f"{exe} {t.get('args') or ''}".strip(), "exe": exe,
                      "enabled": t.get("state") != "Disabled", "disabled_at": None,
                      "scope": "all" if t.get("boot") or (t.get("user") or "").upper() in ("SYSTEM", "S-1-5-18") else "user",
                      "location": "Task Scheduler" + (" · " + full if full else ""), "task_delay": t.get("delay") or "",
                      "ref": {"task": full}})
    for s in data.get("services") or []:
        exe = _service_exe(s.get("path"))
        mode = (s.get("mode") or "").lower()
        if s.get("name") in remembered and mode == "manual":
            pass  # turned to Manual from here: keep listing it so it can be turned back on
        elif mode != "auto" or _windows_path(exe) or not exe:
            continue
        locked = (s.get("name") or "").lower() in LOCKED_SERVICES or "windows defender" in exe.lower()
        it = {"kind": "service", "name": s.get("display") or s.get("name"), "command": s.get("path") or "", "exe": exe,
              "enabled": mode == "auto", "disabled_at": None, "scope": "all", "location": "Service · " + (s.get("name") or ""),
              "service_state": s.get("state"), "delayed": bool(s.get("delayed")), "locked": locked, "desc": s.get("desc") or "",
              "ref": {"service": s.get("name")}}
        items.append(it)
        it["_pid"] = s.get("pid") or 0

    if job:
        job.update(message="timing")
    boot = data.get("boot")
    session = data.get("session")
    procs = data.get("procs") or []
    explorers = [p["start"] for p in procs if p.get("start") and p.get("session") == session
                 and os.path.basename(p.get("path") or "").lower() == "explorer.exe"]
    logon = min(explorers) if explorers else boot
    lnk_targets = {(k or "").lower(): v for k, v in (data.get("lnk") or {}).items()}
    vi = data.get("vi") or {}
    admin = winapi.is_admin()
    for it in items:
        if it["kind"] == "folder" and it["exe"].lower() in lnk_targets:
            target, args = (lnk_targets[it["exe"].lower()] + ["", ""])[:2]
            if target:
                it["command"] = f'"{target}" {args}'.strip()
                it["exe"] = target
        exe = it["exe"]
        info = vi.get(exe.lower()) if exe else None
        it["publisher"], it["description"] = (info + [None, None])[:2] if info else (None, None)
        it["exists"] = bool(exe) and os.path.exists(exe)
        if it["kind"] == "service":
            pid = it.pop("_pid", 0)
            mine = [p for p in procs if pid and p.get("pid") == pid]
        else:
            mine = [p for p in match_processes(exe, procs, it["command"]) if p.get("session") == session or it["scope"] == "all"]
        it["processes"] = len(mine)
        it["running"] = bool(mine)
        it["ram"] = sum(p.get("ram") or 0 for p in mine)
        it["cpu"] = round(sum(p.get("cpu") or 0 for p in mine), 1)
        # A turned-off entry did not start anything at this sign-in, even if the app is open now.
        it["delay"], it["late"] = timing(mine, logon or 0, boot or 0, service=it["kind"] == "service") if it["enabled"] else (None, False)
        it["impact"] = impact(it["ram"], it["cpu"], it["running"])
        advice, note = known(os.path.basename(exe), it["name"], it["ref"].get("family"), it["ref"].get("service"), it["ref"].get("task"))
        it["advice"], it["note"] = advice, note
        if it.get("locked"):
            it["advice"] = "keep"
        it["needs_admin"] = it["kind"] == "service" or (it["kind"] in ("run", "folder") and it["scope"] == "all") or \
            (it["kind"] == "task" and it["scope"] == "all")
        it["can_toggle"] = not it.get("locked") and not it.get("policy")
        it["admin_ok"] = admin
        it["id"] = it["kind"] + ":" + json.dumps(it["ref"], sort_keys=True)

    items.sort(key=lambda x: (not x["enabled"], x["kind"] == "service", x["delay"] is None, x["delay"] or 0, x["name"].lower()))
    result = {"items": items, "boot": boot, "logon": logon, "logon_after_boot": round(logon - boot, 1) if boot and logon else None,
              "admin": admin, "perf": data.get("perf") or [], "slow": data.get("slow") or []}
    result["history"] = _remember(result)
    return result


def _remember(result):
    """Keep the timing of the last 15 boots, one entry per boot."""
    hist = fsutil.load_json(HISTORY_FILE, [])
    if not isinstance(hist, list):
        hist = []
    boot = result.get("boot")
    on_time = [it for it in result["items"] if it["enabled"] and it["delay"] is not None and not it["late"] and it["kind"] != "service"]
    entry = {"boot": boot, "logon_after_boot": result.get("logon_after_boot"),
             "last": max((it["delay"] for it in on_time), default=None),
             "last_name": max(on_time, key=lambda it: it["delay"])["name"] if on_time else None,
             "count": sum(1 for it in result["items"] if it["enabled"] and it["kind"] != "service"),
             "ram": sum(it["ram"] for it in on_time)}
    if boot:
        hist = [h for h in hist if h.get("boot") != boot] + [entry]
        hist = sorted(hist, key=lambda h: h.get("boot") or 0)[-15:]
        try:
            fsutil.save_json(HISTORY_FILE, hist)
        except OSError:
            pass
    return list(reversed(hist))


# ---------------------------------------------------------------- changing

def _q(s):
    if '"' in s or "\n" in s:
        raise ValueError("unsupported name")
    return '"' + s + '"'


def _elevated(cmdline, timeout=120):
    """Run a cmd.exe line, through one UAC prompt when SpaceSweep isn't administrator. -> exit code."""
    if winapi.is_admin():
        rc, _ = winapi.run_hidden(["cmd", "/d", "/c", cmdline], timeout=timeout)
        return rc
    arg = ("/d /c \"" + cmdline + "\"").replace("'", "''")
    script = ("try { $p = Start-Process -FilePath cmd.exe -ArgumentList '%s' -Verb RunAs -WindowStyle Hidden -Wait -PassThru "
              "-ErrorAction Stop; exit $p.ExitCode } catch { exit %d }") % (arg, ERROR_CANCELLED)
    rc, _ = winapi.run_hidden(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=timeout + 60)
    return rc


def _result(rc):
    if rc == 0:
        return {"ok": True}
    return {"ok": False, "error": "cancelled" if rc == ERROR_CANCELLED else "failed", "code": rc}


def _set_approved(ref, enabled):
    value = approved_value(enabled)
    key = APPROVED + "\\" + ref["sub"]
    if ref["hive"] == "HKCU":
        with winreg.CreateKeyEx(HKCU, key, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, ref["name"], 0, winreg.REG_BINARY, value)
        return {"ok": True}
    if winapi.is_admin():
        with winreg.CreateKeyEx(HKLM, key, 0, winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
            winreg.SetValueEx(k, ref["name"], 0, winreg.REG_BINARY, value)
        return {"ok": True}
    return _result(_elevated(f"reg add {_q('HKLM\\' + key)} /v {_q(ref['name'])} /t REG_BINARY /d {value.hex()} /f /reg:64"))


def _set_packaged(ref, enabled):
    with winreg.OpenKey(HKCU, PACKAGED + "\\" + ref["family"] + "\\" + ref["task"], 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
        state = winreg.QueryValueEx(k, "State")[0]
        if state in (3, 4):
            return {"ok": False, "error": "policy"}
        winreg.SetValueEx(k, "State", 0, winreg.REG_DWORD, 2 if enabled else 1)
    return {"ok": True}


def _set_task(ref, enabled):
    args = ["schtasks", "/change", "/tn", ref["task"], "/enable" if enabled else "/disable"]
    rc, _ = winapi.run_hidden(args, timeout=60)
    if rc == 0:
        return {"ok": True}
    return _result(_elevated(f"schtasks /change /tn {_q(ref['task'])} {'/enable' if enabled else '/disable'}"))


def _set_service(ref, enabled, delayed=False):
    name = ref["service"]
    if name.lower() in LOCKED_SERVICES or not re.fullmatch(r"[\w.\- ]+", name):
        return {"ok": False, "error": "locked"}
    settings = fsutil.load_json("settings.json", {})
    remembered = settings.get(SETTINGS_KEY, {})
    if enabled:
        mode = remembered.get(name, "auto")
    else:
        mode = "demand"
    res = _result(_elevated(f"sc config {_q(name)} start= {mode}"))
    if res["ok"]:
        if enabled:
            remembered.pop(name, None)
        else:
            remembered[name] = "delayed-auto" if delayed else "auto"
        settings[SETTINGS_KEY] = remembered
        fsutil.save_json("settings.json", settings)
    return res


def set_enabled(kind, ref, enabled, delayed=False):
    """Turn one startup entry on or off. Takes effect at the next sign-in; nothing running is closed."""
    if not winapi.IS_WINDOWS:
        return {"ok": False, "error": "windows"}
    enabled = bool(enabled)
    if kind in ("run", "folder"):
        if ref.get("hive") not in ("HKCU", "HKLM") or ref.get("sub") not in ("Run", "Run32", "StartupFolder"):
            raise ValueError("bad entry")
        return _set_approved(ref, enabled)
    if kind == "packaged":
        return _set_packaged(ref, enabled)
    if kind == "task":
        return _set_task(ref, enabled)
    if kind == "service":
        return _set_service(ref, enabled, delayed)
    raise ValueError("unknown kind")


def close_now(exe):
    """Close a running startup app now (its own processes only, by image path)."""
    if not exe or not os.path.isfile(exe) or _windows_path(exe):
        return {"ok": False, "error": "refused"}
    script = ("$p = '%s'; Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -eq $p } | "
              "ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }") % exe.replace("'", "''")
    rc, _ = winapi.run_hidden(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=60)
    return {"ok": rc == 0}
