"""Offline packaged smoke test. Run after tools/build.py under CPython 3.7.
Uses a temporary Mods folder, mock game UI and fake GitHub response. No live network.
"""
import json
import os
import shutil
import sys
import tempfile
import types
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
S = types.SimpleNamespace
events = []
dialogs = []
commands = {}
opened = []
calls = []


class Zone:
    def on_loading_screen_animation_finished(self):
        return 123


zone = Zone()


def command(name, **kwargs):
    def register(fn):
        commands[name] = fn
        return fn
    return register


def alarm(owner, duration, fn):
    record = S(duration=duration, fn=fn)
    events.append(record)
    return record


def step():
    event = events.pop(0)
    event.fn(event)


class Window:
    @classmethod
    def TunableFactory(cls):
        return S(default=cls)

    def __init__(self, owner, title, text, **kwargs):
        self.title = title()
        self.message = text()
        self.extra = ()

    def set_responses(self, responses):
        self.extra = responses

    def show_dialog(self, on_response=None):
        self.respond = lambda button: on_response(S(response=button))
        dialogs.append(self)


def setup():
    log = S(info=lambda *a: None, warn=lambda *a: None, error=lambda *a: None, exception=lambda *a: None)
    sims4 = types.ModuleType("sims4")
    sys.modules["sims4"] = sims4
    sys.modules["sims4.log"] = sims4.log = S(Logger=lambda *a, **kw: log)
    sys.modules["sims4.commands"] = sims4.commands = S(
        Command=command, CommandType=S(Live=1), CheatOutput=lambda _id: print)
    sys.modules["sims4.localization"] = S(LocalizationHelperTuning=S(get_raw_text=lambda text: text))
    sys.modules["ui"] = types.ModuleType("ui")
    sys.modules["ui.ui_dialog"] = S(ButtonType=S(DIALOG_RESPONSE_OK=1, DIALOG_RESPONSE_CUSTOM_1=3),
                                   UiDialogOk=Window, UiDialogOkCancel=Window, UiDialogResponse=S)
    sys.modules["services"] = S(current_zone=lambda: zone, active_sim_info=lambda: S(),
                                ui_dialog_service=lambda: S(auto_respond=False), get_locale=lambda: "zh_CN")
    sys.modules["alarms"] = S(add_alarm_real_time=alarm)
    sys.modules["clock"] = S(interval_in_real_seconds=lambda x: x)
    sys.modules["zone"] = S(Zone=Zone)
    os.startfile = opened.append


def run(directory):
    folder = os.path.join(directory, "Mods", "41_SimTurbo")
    os.makedirs(folder)
    with open(os.path.join(directory, "GameVersion.txt"), "wb") as out:
        out.write(b"\r\x00\x00\x001.130.84.1020")
    for name in ("SimTurbo_L1", "SimTurbo_UpdateChecker", "SimTurbo_Profiler"):
        archive = shutil.copy(os.path.join(DIST, name + ".ts4script"), folder)
        sys.path.insert(0, archive)
        with zipfile.ZipFile(archive) as z:
            for path in z.namelist():
                if path.endswith(".py"):
                    with open(os.path.join(ROOT, "src", path), "rb") as src:
                        assert z.read(path) == src.read()
    setup()
    import simturbo_l1
    from simturbo_l1 import notices
    from simturbo_l1.config import CONFIG
    from simturbo_updates import updates
    assert CONFIG.compat_report["game"] == "1.130.84.1020"
    assert "simturbo.updates" in commands and "simturbo.compat" in commands
    assert "simturbo_updates.transport" not in sys.modules
    assert zone.on_loading_screen_animation_finished() == 123
    step()
    if CONFIG.compat_blocked:
        assert "simturbo.compat" in dialogs.pop().message
        step()
    checker = notices._get_checker()
    assert checker.enabled is None and checker.worker is None and not calls
    def fake():
        calls.append(1)
        return json.dumps(dict(tag_name="v99999999.1.1", draft=False, prerelease=False))
    checker.fetch = fake
    prompt = dialogs.pop()
    assert "GitHub" in prompt.message and simturbo_l1.__version__ in prompt.title
    prompt.respond(1)
    checker.worker.join(3)
    step()
    notice = dialogs.pop()
    assert "99999999.1.1" in notice.message and len(notice.extra) == 1
    assert not opened
    notice.respond(3)
    assert checker.skipped == "99999999.1.1"
    step()
    assert not dialogs and not opened and calls == [1]
    checker.skipped = ""
    step()
    dialogs.pop().respond(1)
    assert opened == [updates.RELEASES] and calls == [1]
    # Capture localized output before the first command, including on ASCII-only CI consoles.
    output = []
    sys.modules["sims4"].commands.CheatOutput = lambda conn: output.append
    commands["simturbo.updates"]("off")
    assert any("已关闭" in text for text in output)
    assert updates.Checker(folder, simturbo_l1.__version__).enabled is False
    assert "simturbo_updates.transport" not in sys.modules
    import simturbo_profiler.commands as prof
    from simturbo_l1 import strings, commands as core
    import string
    for table in (strings.TEXT, prof.TEXT):
        for key, row in table.items():
            fields = lambda item: [(name, fmt) for _, name, fmt, _ in string.Formatter().parse(item) if name is not None]
            assert len(row) == 5 and all(fields(x) == fields(row[0]) for x in row), key

    # Exercise commands with in-memory output and without changing any real player state.
    CONFIG.stats["reservation_empty_fastpaths"] = 2500
    prof.write_report_file = lambda *a, **kw: ("latest.txt", "saved.txt")
    prof.start_cprofile = lambda seconds: (True, "")
    core.cache_accel.apply_state = lambda: None
    core.hotpath_accel.apply_state = lambda: None
    for code, expected in (("en_US", "Compatibility"), ("zh_CN", "兼容性"), ("zh_Hant", "相容性"),
                           ("ja_JP", "互換性"), ("ko_KR", "호환성"), ("fr_FR", "Compatibility")):
        sys.modules["services"].get_locale = lambda: code
        for cmd in ("simturbo.status", "simturbo.help", "simturbo.compat", "simturbo.modules",
                    "simturbo.stats", "simturbo.counters", "simturbo.diag", "simturbo.updates",
                    "simturbo.topk", "simprof.status", "simprof.dump", "simprof.mark", "simprof.cprof", "simprof.reset"):
            output.clear()
            commands[cmd]()
            assert output, cmd
            if cmd == "simturbo.compat":
                assert expected in output[0], (code, output)
        prof.STORE.current.record_frame(40.0, False, "NORMAL", 99, 3, {"Example": 1.0})
        commands["simprof.status"]()
        assert any("P99" in text for text in output)
        commands["simturbo.l1"]("off")
        commands["simturbo.l1"]("on")
        commands["simturbo.mod"]("ini_cache", "off")
        commands["simturbo.mod"]("ini_cache", "on")
        assert all("{}" not in text for text in output)
    assert calls == [1]
    print("PASS: five locales and fallback, command formatting, Profiler and switches")
    print("PASS: packaged compatibility, consent, new release, skip, fixed GitHub URL and opt-out")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        run(folder)
