"""Opt-in only. Persist the attempt before starting one background HTTPS request.
All game APIs and settings writes run on the simulation thread.
"""
import json
import os
import re
import time

RELEASES = "https://github.com/SupersetFish/SimTurbo/releases/latest"
DAY = 86400


def version(tag):
    if not isinstance(tag, str) or not re.fullmatch(r"v?[0-9]{1,8}\.[0-9]{1,8}\.[0-9]{1,8}", tag):
        return None
    return tuple(int(part) for part in tag.lstrip("v").split("."))


def release(text):
    info = json.loads(text)
    if not isinstance(info, dict) or info.get("draft") is not False or info.get("prerelease") is not False:
        raise ValueError("Expected a published stable release")
    tag = info.get("tag_name")
    if not version(tag):
        raise ValueError("Unexpected tag")
    return tag.lstrip("v")


class Checker:
    def __init__(self, folder, current, fetch=None, now=time.time):
        self.path = os.path.join(folder, "SimTurbo_Updates.json")
        self.current = version(current)
        self.fetch = fetch
        self.now = now
        self.enabled = None
        self.last = 0
        self.latest = ""
        self.skipped = ""
        self.remind = 0
        self.state = "idle"
        self.worker = None
        self.answer = None
        self.request_id = 0
        self.open = False
        try:
            with open(self.path, encoding="utf8") as stream:
                cfg = json.load(stream)
            for key in ("last", "remind"):
                if type(cfg.get(key)) is int and cfg[key] >= 0:
                    setattr(self, key, cfg[key])
            for key in ("latest", "skipped"):
                if version(cfg.get(key)):
                    setattr(self, key, cfg[key])
            if type(cfg.get("enabled")) is bool:
                self.enabled = cfg["enabled"]
        except (OSError, TypeError, ValueError, AttributeError):
            pass

    def save(self):
        try:
            data = {k: getattr(self, k) for k in ("enabled", "last", "latest", "skipped", "remind")}
            with open(self.path + ".tmp", "w", encoding="utf8") as f:
                json.dump(data, f, indent=2, sort_keys=True)
            os.replace(self.path + ".tmp", self.path)
            return True
        except OSError:
            self.state = "settings write failed"
            return False

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        self.request_id += 1
        self.state = "idle" if self.enabled else "off"
        if not self.save():
            self.enabled = False
            return False
        if enabled:
            self.start()
        return True

    def start(self):
        if self.enabled is not True or self.worker is not None or not self.current:
            return
        now = int(self.now())
        if self.last and now - self.last < DAY:
            return
        import threading
        self.last = now
        if not self.save():
            return
        request_id = self.request_id
        self.state = "checking"

        def run():
            try:
                fetch = self.fetch
                if fetch is None:
                    from simturbo_updates.transport import fetch_latest
                    fetch = fetch_latest
                result = release(fetch())
            except Exception:
                result = None
            self.answer = (request_id, result)

        try:
            self.worker = threading.Thread(target=run, name="SimTurboRelease", daemon=True)
            self.worker.start()
        except Exception:
            self.state = "unavailable"
            self.worker = None

    def poll(self):
        if self.worker is not None and not self.worker.is_alive():
            self.worker = None
            answer, self.answer = self.answer, None
            if answer and answer[0] == self.request_id and self.enabled:
                if answer[1]:
                    self.latest = answer[1]
                    self.state = "ok"
                    self.save()
                else:
                    self.state = "unavailable"
        latest = version(self.latest)
        return bool(self.enabled and self.current and latest and latest > self.current
                    and latest != version(self.skipped) and self.now() >= self.remind)

    def tick(self, dialog, tr):
        if self.open:
            return
        if self.enabled is None:
            def decide(action):
                if self.enabled is not None or not self.open:
                    return
                self.open = False
                self.set_enabled(action == "yes")
            self.open = True
            try:
                dialog(tr("consent"), tr("allow"), tr("decline"), decide)
            except Exception:
                self.open = False
                raise
            return
        if not self.enabled:
            return
        self.start()
        if not self.poll() or self.worker is not None:
            return
        tag = self.latest

        def action(selected):
            if not self.enabled or not self.open:
                return
            self.open = False
            if selected == "skip":
                self.skipped = tag
            else:
                self.remind = int(self.now()) + DAY
            self.save()
            if selected == "yes":
                try:
                    os.startfile(RELEASES)
                except OSError:
                    self.state = "open github.com/SupersetFish/SimTurbo/releases/latest"

        self.open = True
        try:
            dialog(tr("available").format(tag), tr("view"), tr("later"), action, tr("skip"))
        except Exception:
            self.open = False
            raise

    def status(self):
        mode = "ask" if self.enabled is None else ("on" if self.enabled else "off")
        wait = max(0, self.last + DAY - int(self.now()))
        return "GitHub={} | {} | latest={} | skipped={} | next check in {} min".format(
            mode, self.state, self.latest or "-", self.skipped or "-", (wait + 59) // 60)
