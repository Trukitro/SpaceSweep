from spacesweep import startup


def test_exe_from_command():
    exists = {r"C:\Program Files\LM Studio\LM Studio.exe", r"C:\Program Files (x86)\Iriun Webcam\IriunWebcam.exe"}.__contains__
    assert startup.exe_from_command(r'"C:\a b\x.exe" -silent', exists) == r"C:\a b\x.exe"
    assert startup.exe_from_command(r"C:\Program Files\LM Studio\LM Studio.exe --run-as-service", exists) == r"C:\Program Files\LM Studio\LM Studio.exe"
    assert startup.exe_from_command(r"C:\Program Files (x86)\Iriun Webcam\IriunWebcam.exe --tray", exists) == r"C:\Program Files (x86)\Iriun Webcam\IriunWebcam.exe"
    assert startup.exe_from_command(r"C:\Missing Dir\tool.exe /x", lambda p: False) == r"C:\Missing Dir\tool.exe"
    assert startup.exe_from_command("", exists) == ""


def test_approved_roundtrip():
    assert startup.approved_state(None) == (True, None)
    assert startup.approved_state(startup.approved_value(True)) == (True, None)
    on, when = startup.approved_state(startup.approved_value(False, now=1_800_000_000))
    assert not on and abs(when - 1_800_000_000) < 1
    assert startup.approved_value(False)[0] == 3 and len(startup.approved_value(False)) == 12
    assert startup.approved_state(bytes([6]) + bytes(11))[0] is True   # 06 = on (set by policy/other tools)
    assert startup.approved_state(bytes([7]) + bytes(11))[0] is False


def test_packaged_and_names():
    assert [startup.packaged_enabled(s) for s in range(5)] == [False, False, True, False, True]
    assert startup.pretty_package("OpenAI.Codex_2p2nqsd0c76g0") == "Codex"
    assert startup.pretty_package("MSTeams_8wekyb3d8bbwe") == "MSTeams"
    assert startup.pretty_package("40459File-New-Project.EarTrumpet_1sdd7yawvg6ne") == "Ear Trumpet"


def test_known_order_and_defaults():
    assert startup.known("ms-teams.exe")[0] == "off"
    assert startup.known("codex-windows-sandbox-service.exe", "CodexSandboxService.OpenAI.Codex")[0] == "optional"
    assert startup.known("OneDriveLauncher.exe")[0] == "optional"
    assert "Desvincular" in startup.known("onedrive.exe")[1]["es"]
    assert startup.known("totally-unknown.exe") == (None, None)


def test_impact():
    mb = 2**20
    assert startup.impact(0, 0, False) == "none"
    assert startup.impact(500 * mb, 1, True) == "high"
    assert startup.impact(150 * mb, 1, True) == "medium"
    assert startup.impact(20 * mb, 1, True) == "low"


def test_match_and_timing():
    procs = [{"pid": 1, "path": r"C:\Users\u\AppData\Local\Discord\app-1.0.9\Discord.exe", "start": 1037.0},
             {"pid": 2, "path": r"C:\Users\u\AppData\Local\Discord\app-1.0.9\Discord.exe", "start": 1040.0},
             {"pid": 3, "path": r"C:\Windows\System32\rundll32.exe", "start": 1001.0},
             {"pid": 4, "path": r"C:\Program Files\Steam\steam.exe", "start": 1053.0}]
    d = startup.match_processes(r"C:\Users\u\AppData\Local\Discord\Update.exe", procs, "--processStart Discord.exe")
    assert [p["pid"] for p in d] == [1, 2]
    assert startup.match_processes(r"C:\Windows\system32\rundll32.exe", procs) == []   # generic host: never guessed
    assert [p["pid"] for p in startup.match_processes(r"c:\program files\steam\STEAM.exe", procs)] == [4]
    assert startup.timing(d, logon=1000, boot=980) == (37.0, False)
    assert startup.timing([{"start": 990}], logon=1000, boot=980, service=True) == (10.0, False)
    assert startup.timing([{"start": 3000}], logon=1000, boot=980) == (2000.0, True)
    assert startup.timing([], logon=1000, boot=980) == (None, False)


def test_set_enabled_validates():
    import pytest
    if not startup.winapi.IS_WINDOWS:
        return
    with pytest.raises(ValueError):
        startup.set_enabled("run", {"hive": "HKCU", "sub": "Evil", "name": "x"}, False)
    with pytest.raises(ValueError):
        startup.set_enabled("nope", {}, False)
    assert startup.set_enabled("service", {"service": "WinDefend"}, False) == {"ok": False, "error": "locked"}
