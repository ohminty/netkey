"""Restart or shut down the Pi from the web GUI (root, netkey-power.service).

The web GUI (user netkey) can't do this itself. After checking the admin password it writes a request to
/var/lib/netkey/power-request.json; netkey-power.path then starts this module as root, which:

  1. takes the request and deletes it before anything else, so it can never be carried out twice
  2. accepts one of two words, for this boot only and at most a minute old. Age is time since boot: a Pi has no
     battery clock, so the time of day can jump after a restart
  3. says no while NetKey is being updated or Debian packages are being installed
  4. answers in /run/netkey-power/status.json (root-owned, read by the GUI), waits a moment so that the browser gets
     the answer, and asks systemd for a normal restart or shutdown: services stop and disks are written out
"""
import fcntl
import json
import logging
import os
import re
import subprocess
import sys
import time

from . import updater as up

log = logging.getLogger("netkey")

REQUEST_FILE = "power-request.json"         # in the state dir (/var/lib/netkey): written by the web GUI
RUN_DIR = "/run/netkey-power"
STATUS_FILE = "status.json"
ACTIONS = {"restart": "reboot", "shutdown": "poweroff"}      # what the GUI may ask -> the systemctl verb
REQUEST_MAX_AGE_S = 60
REQUEST_MAX_BYTES = 1024
ANSWER_S = 3                                # between the answer and the restart
DPKG_LOCKS = ("/var/lib/dpkg/lock-frontend", "/var/lib/dpkg/lock")
ID_RE = re.compile(r"^[0-9a-f]{16}$")


def boot_id():
    with open("/proc/sys/kernel/random/boot_id") as f:
        return f.read().strip()


def uptime():
    with open("/proc/uptime") as f:
        return float(f.read().split()[0])


def read_status(run_dir=RUN_DIR):
    return up.read_json(os.path.join(run_dir, STATUS_FILE)) or {}


class Power:
    def __init__(self, state_dir, run_dir=RUN_DIR, work_dir=up.WORK_DIR, dpkg_locks=DPKG_LOCKS, boot=boot_id,
                 uptime=uptime, call=subprocess.run, sleep=time.sleep):
        self.state_dir, self.run_dir, self.work_dir, self.dpkg_locks = state_dir, run_dir, work_dir, dpkg_locks
        self.boot, self.uptime, self.call, self.sleep = boot, uptime, call, sleep
        self.held = []

    def take_request(self):
        """{"action", "id"} or None. The file is gone afterwards, on the memory card too; if not, there is no request."""
        path = os.path.join(self.state_dir, REQUEST_FILE)
        raw = None
        try:
            raw = up.read_untrusted(path, REQUEST_MAX_BYTES)
        except FileNotFoundError:
            return None
        except (OSError, ValueError) as e:
            log.warning("power: ignoring a bad request file: %s", e)
        try:
            os.unlink(path)
            fd = os.open(self.state_dir, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except OSError as e:
            log.error("power: ignoring a request that can't be deleted: %s", e)
            return None
        try:
            d = json.loads(raw or b"")
        except ValueError:
            d = None
        if not isinstance(d, dict):
            return None
        action, rid, at = d.get("action"), d.get("id"), d.get("uptime")
        if not isinstance(action, str) or action not in ACTIONS or not isinstance(rid, str) or not ID_RE.match(rid) \
                or not isinstance(at, (int, float)) or isinstance(at, bool):
            log.warning("power: ignoring a malformed request")
            return None
        if d.get("boot") != self.boot() or not 0 <= self.uptime() - at <= REQUEST_MAX_AGE_S:
            log.warning("power: ignoring an old request")
            return None
        return {"action": action, "id": rid}

    def blocked(self):
        """Why the Pi has to stay on for now, or None. Keeps the update lock, so no update starts in between."""
        if os.path.lexists(os.path.join(self.state_dir, up.REQUEST_FILE)):
            return "NetKey is being updated. Try again when the update is done."
        try:
            f = open(os.path.join(self.work_dir, "lock"))
        except FileNotFoundError:
            f = None                                # never updated from the web page
        if f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                f.close()
                return "NetKey is being updated. Try again when the update is done."
            self.held.append(f)
        for path in self.dpkg_locks:                # dpkg and apt hold a write lock while they work
            try:
                f = open(path)
            except FileNotFoundError:
                continue
            with f:
                try:
                    fcntl.lockf(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
                except OSError:
                    return "The Pi is installing system updates. Try again in a few minutes."
        return None

    def answer(self, req, state, message=""):
        up.write_json(os.path.join(self.run_dir, STATUS_FILE),
                      {"id": req["id"], "action": req["action"], "state": state, "message": message})

    def run(self):
        req = self.take_request()
        if not req:
            return 0
        try:
            why = self.blocked()
            if why:
                log.warning("power: %s refused: %s", req["action"], why)
                self.answer(req, "refused", why)
                return 0
            log.warning("power: %s asked for in the web GUI", req["action"])
            self.answer(req, "started")
            self.sleep(ANSWER_S)
            r = self.call(["systemctl", "--no-block", ACTIONS[req["action"]]], stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=30)
            if r.returncode:
                log.error("power: systemctl failed: %s", (r.stderr or "").strip()[:300])
                self.answer(req, "failed", "The Pi did not accept it. See the diagnostics report.")
                return 1
            return 0
        except Exception as e:
            log.exception("power: failed")
            self.answer(req, "failed", f"It did not work: {type(e).__name__}")
            return 1
        finally:
            for f in self.held:
                f.close()


def run(state_dir):
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s", stream=sys.stderr)
    return Power(state_dir).run()
