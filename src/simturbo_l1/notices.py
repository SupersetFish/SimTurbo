"""Game-thread dialogs and wall-clock alarms. Optional network code lives in a separate ZIP."""
import functools

from simturbo_l1.config import CONFIG
from simturbo_l1.strings import language, tr as label

_checker = None
_alarm = None
_warned = False
_installed = False
_problem = ""
_TEXT = {
    "consent": (
        "Check GitHub for new SimTurbo releases? At most once a day, only while playing. GitHub sees your IP. No save data, login, or automatic downloads. Change with simturbo.updates on/off.",
        "允许 SimTurbo 在游戏中检查 GitHub 正式版吗？每天最多一次。GitHub 可见你的 IP，不上传存档、无需登录、不自动下载。可用 simturbo.updates on/off 更改。",
        "允許 SimTurbo 在遊戲中檢查 GitHub 正式版嗎？每天最多一次。GitHub 可見你的 IP，不上傳存檔、不需登入、不會自動下載。可用 simturbo.updates on/off 更改。",
        "GitHub で SimTurbo の正式版を確認しますか？プレイ中に 1 日 1 回まで。IP は GitHub に伝わります。セーブの送信、ログイン、自動ダウンロードはありません。変更は simturbo.updates on/off。",
        "GitHub에서 SimTurbo 정식 버전을 확인할까요? 플레이 중 하루 한 번만 확인합니다. GitHub에 IP가 보입니다. 저장 파일 전송, 로그인, 자동 다운로드는 없습니다. simturbo.updates on/off로 변경하세요."),
    "allow": ("Allow", "允许", "允許", "許可", "허용"),
    "decline": ("Keep offline", "保持离线", "保持離線", "オフラインのまま", "오프라인 유지"),
    "available": ("SimTurbo v{} is available. View the official release on GitHub?", "SimTurbo v{} 已发布。要查看 GitHub 官方发布页吗？", "SimTurbo v{} 已發布。要查看 GitHub 官方發布頁嗎？", "SimTurbo v{} が公開されました。GitHub を開きますか？", "SimTurbo v{} 출시. GitHub에서 확인할까요?"),
    "view": ("View on GitHub", "查看 GitHub", "查看 GitHub", "GitHub を開く", "GitHub 열기"),
    "later": ("Tomorrow", "明天提醒", "明天提醒", "明日通知", "내일 알림"),
    "skip": ("Skip this version", "跳过此版本", "略過此版本", "この版をスキップ", "이 버전 건너뛰기"),
    "blocked": ("Game {}. Disabled {} features after the local compatibility check. See simturbo.compat.",
                "游戏版本 {}。本地兼容性检查已停用 {} 项功能。输入 simturbo.compat 查看详情。",
                "遊戲版本 {}。本機相容性檢查已停用 {} 項功能。輸入 simturbo.compat 查看詳情。",
                "ゲーム {}。互換性チェックで {} 個の機能を停止しました。詳細は simturbo.compat。",
                "게임 {}. 호환성 검사 후 기능 {}개가 비활성화되었습니다. simturbo.compat에서 확인하세요."),
}


def tr(key):
    return _TEXT[key][language()]


def _dialog(message, ok=None, cancel=None, callback=None, skip=None):
    import services
    from sims4.localization import LocalizationHelperTuning
    from ui.ui_dialog import ButtonType, UiDialogOk, UiDialogOkCancel, UiDialogResponse
    from simturbo_l1 import __version__
    if getattr(services.ui_dialog_service(), "auto_respond", False):
        raise RuntimeError("Automated dialogue disabled")
    owner = services.active_sim_info()
    if owner is None:
        raise RuntimeError("No active sim")

    def text(value):
        return lambda *_, **kw: LocalizationHelperTuning.get_raw_text(value)

    args = dict(title=text("SimTurbo v" + __version__), text=text(message))
    if not callback:
        UiDialogOk.TunableFactory().default(owner, **args).show_dialog()
        return
    dialog = UiDialogOkCancel.TunableFactory().default(
        owner, text_ok=text(ok), text_cancel=text(cancel), include_cancel_response=True, **args)
    if skip:
        try:
            dialog.set_responses((UiDialogResponse(dialog_response_id=ButtonType.DIALOG_RESPONSE_CUSTOM_1,
                                                  text=text(skip)),))
        except Exception:
            pass  # Console skip is available on game builds without custom buttons.

    def respond(result):
        selected = result.response
        if selected == ButtonType.DIALOG_RESPONSE_OK:
            callback("yes")
        elif skip and selected == ButtonType.DIALOG_RESPONSE_CUSTOM_1:
            callback("skip")
        else:
            callback("no")

    dialog.show_dialog(on_response=respond)


def _get_checker():
    global _checker
    if _checker is None:
        try:
            from simturbo_updates.updates import Checker
        except ImportError:
            return None
        import os
        from simturbo_l1 import __version__
        _checker = Checker(os.path.dirname(CONFIG.cfg_path), __version__)
    return _checker


def _schedule(zone, seconds):
    import alarms
    import clock
    global _alarm
    _alarm = alarms.add_alarm_real_time(zone, clock.interval_in_real_seconds(seconds), _tick)


def _tick(_handle):
    global _warned, _problem, _alarm
    if _handle is not _alarm:
        return
    _alarm = None
    try:
        import services
        zone = services.current_zone()
        if zone is None:
            return
        if services.active_sim_info() is None:
            _schedule(zone, 30)
            return
        if CONFIG.compat_blocked and not _warned:
            _dialog(tr("blocked").format(CONFIG.compat_report.get("game", "?"), len(CONFIG.compat_blocked)))
            _warned = True
            _schedule(zone, 30)
            return
        checker = _get_checker()
        if checker:
            checker.tick(_dialog, tr)
            if checker.enabled is not False:
                _schedule(zone, 3 if checker.worker or checker.open else 900)
    except Exception as exc:
        _problem = type(exc).__name__


def install():
    global _installed
    if _installed:
        return
    import zone
    original = zone.Zone.on_loading_screen_animation_finished

    @functools.wraps(original)
    def finished(self, *args, **kwargs):
        global _problem
        result = original(self, *args, **kwargs)
        try:
            if _checker:
                _checker.open = False
            _schedule(self, 5)
        except Exception as exc:
            _problem = type(exc).__name__
        return result

    zone.Zone.on_loading_screen_animation_finished = finished
    _installed = True


def command(action):
    import services
    from simturbo_l1 import __version__
    checker = _get_checker()
    title = "[SimTurbo]  " + label("updates")
    if checker is None:
        return [title, "  " + label("no_checker") + "  ·  SimTurbo_UpdateChecker.ts4script"]
    from simturbo_updates.updates import version, DAY
    message = None
    if action in ("on", "off"):
        checker.open = False
        checker.set_enabled(action == "on")
    elif action == "skip":
        if (version(checker.latest) and checker.current and version(checker.latest) > checker.current):
            checker.skipped = checker.latest
            checker.save()
        else:
            message = label("norelease")
    elif action == "unskip":
        checker.skipped = ""
        checker.remind = 0
        checker.save()
        message = label("unskip")
    elif action == "check":
        if checker.enabled:
            checker.start()
        else:
            message = label("enablefirst") + "  →  simturbo.updates on"
    elif action != "status":
        return [label("usage") + "  ·  simturbo.updates on / off / check / skip / unskip / status"]
    if action in ("on", "check", "unskip") and checker.enabled:
        zone = services.current_zone()
        if zone is not None:
            _schedule(zone, 3)
    checker.poll()
    state = "ask" if checker.enabled is None else "on" if checker.enabled else "off"
    lines = [title + "  ·  " + label(state), "  " + label("current") + "  ·  v" + __version__]
    if message:
        lines.append("  " + message)
    if checker.state == "settings write failed":
        lines.append("  " + label("savefail", "SimTurbo_Updates.json"))
    elif checker.state in ("checking", "unavailable") and checker.enabled:
        lines.append("  " + label(checker.state))
    elif checker.state.startswith("open "):
        lines.append("  " + label("open_error") + "  ·  " + checker.state[5:])
    if checker.latest:
        latest = version(checker.latest)
        suffix = ""
        if checker.current and checker.state not in ("checking", "unavailable"):
            badge = "newer" if latest > checker.current else "similar" if latest < checker.current else "uptodate"
            suffix = "  ·  " + label(badge)
        lines.append("  {}  ·  v{}{}".format(label("latest"), checker.latest, suffix))
    if checker.skipped:
        lines.append("  {}  ·  v{}".format(label("skipped"), checker.skipped))
    if checker.enabled and checker.last and checker.state != "checking":
        minutes = max(0, (checker.last + DAY - int(checker.now()) + 59) // 60)
        if minutes:
            lines.append("  " + label("retry", *divmod(minutes, 60)))
    if _problem:
        lines.append("  " + label("ui_error") + "  ·  " + _problem)
    return lines
