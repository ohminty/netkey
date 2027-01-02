"""Updates of the operating system (root). Found once a day, installed only when an admin approves them in the GUI.

  netkey-system.timer     looks for updates: refreshes the system's package lists and counts what is waiting. It waits
                          for a later turn while someone is in a party or a call
  netkey-update.service   installs them, or looks at once, when an admin asks in the GUI (see updater.py, whose lock,
                          progress and history this uses). The request holds no names of packages, only "install" or
                          "look"; what gets installed is what the system's own, signed package sources offer

Settings files that someone changed are kept, and the box never restarts by itself. Nothing is removed, apart from
Linux kernels that a newer one replaced, and those only on the ready-made card: they would fill it up in the end.
What is waiting goes to /var/lib/netkey-update/system.json.

Which of them are security fixes: 32-bit Raspberry Pi OS does not say, and neither do packages that Raspberry Pi
builds itself. Debian publishes the list of its security fixes, so a package counts when Debian has fixed something in
it since the version on this box. The Linux kernel is Raspberry Pi's own, and is told apart as "kernel".
"""
import contextlib
import fcntl
import http.client
import logging
import lzma
import os
import re
import subprocess
import threading
import time

log = logging.getLogger("netkey")

INFO_FILE = "system.json"
ACTIONS = ("install", "look")
LOOK_EVERY_S = 20 * 3600
LOOKING_MAX_S = 30 * 60                      # a look that started longer ago than this was cut short
LISTED_MAX = 300                             # packages by name for the GUI
SECURITY_URL = "https://deb.debian.org/debian-security/dists/{}-security/main/binary-{}/Packages.xz"
SECURITY_MAX_BYTES = 20 * 1048576
# "Inst NAME [INSTALLED] (NEW ORIGINS [ARCH]) ..."; a new package has no installed version
OLD_KERNEL = re.compile(r"^Remv (linux-(?:image|headers|kbuild)-\d\S*) ", re.M)
INST = re.compile(r"^Inst (\S+) (?:\[([^\]]+)\] )?\((\S+) ([^)]*)\)")
KEEP_SETTINGS = ["-o", "Dpkg::Options::=--force-confdef", "-o", "Dpkg::Options::=--force-confold"]
WAIT = ["-o", "DPkg::Lock::Timeout=300"]


class AptError(Exception):
    pass


def waiting(text):
    """[{name, from, to, labelled}] from what "apt-get -s upgrade" prints. Packages that come along new are left out."""
    out = []
    for line in text.splitlines():
        m = INST.match(line)
        if m and m[2]:
            out.append({"name": m[1], "from": m[2], "to": m[3], "labelled": "Debian-Security" in m[4]})
    return out


def security_versions(text, names):
    """{name: [versions]} for these names, from Debian's list of packages with security fixes."""
    out, name = {}, None
    for line in text.splitlines():
        if line.startswith("Package: "):
            name = line[9:].strip()
        elif line.startswith("Version: ") and name in names:
            out.setdefault(name, []).append(line[9:].strip())
    return out


class SystemUpdates:
    def __init__(self, updater, path="/usr/sbin:/usr/bin:/sbin:/bin", os_release="/etc/os-release", appliance=False,
                 boot=None):
        self.u, self.os_release, self.appliance = updater, os_release, appliance
        self.boot = boot or self.boot_id
        self.env = {"PATH": path, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "DEBIAN_FRONTEND": "noninteractive",
                    "APT_LISTCHANGES_FRONTEND": "none", "NEEDRESTART_SUSPEND": "1"}
        self.info_path = os.path.join(updater.work_dir, INFO_FILE)

    @staticmethod
    def boot_id():
        from .power import boot_id
        return boot_id()

    def info(self, **changes):
        from . import updater as up
        d = up.read_json(self.info_path) or {}
        if changes:
            d.update(changes)
            up.write_json(self.info_path, d)
        return d

    def run(self, *cmd, timeout=1800):
        try:
            r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace",
                               env=self.env, timeout=timeout)
        except (OSError, subprocess.SubprocessError) as e:
            raise AptError(f"{cmd[0]} could not run: {e}") from None
        if r.returncode:
            said = [x for x in r.stderr.splitlines() if x.startswith("E: ")] or r.stderr.splitlines() or ["no reason given"]
            raise AptError(said[0].removeprefix("E: ")[:300])
        return r.stdout

    @contextlib.contextmanager
    def alone(self, wait=True):
        """One at a time for apt's lists. Not the updater's lock, because looking must not keep the box from restarting."""
        with open(os.path.join(self.u.work_dir, "system.lock"), "w") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
            except OSError:
                yield False
            else:
                yield True

    # ---- looking
    def due(self):
        """Once a day, and sooner again after it didn't work. A Pi has no clock of its own: a time in the future
        counts as never."""
        return not 0 <= self.u.now() - (self.info().get("checked") or 0) < LOOK_EVERY_S

    def refresh(self):
        # a source that can't be reached is only a warning to apt, and would look like "nothing is waiting"
        self.run("apt-get", "-q", "-o", "APT::Update::Error-Mode=any", "-o", "Acquire::Retries=3", "update")

    def mark_security(self, found):
        """Sets "security" on each: True, False, or None when nobody could be asked."""
        fixed, names = None, {p["name"] for p in found}
        dest = os.path.join(self.u.work_dir, "security.xz")
        try:
            with open(self.os_release) as f:
                codename = re.search(r'^VERSION_CODENAME="?([a-z]+)"?$', f.read(), re.M)
            arch = self.run("dpkg", "--print-architecture").strip()
            if found and codename and re.fullmatch("[a-z0-9]+", arch) and \
                    self.u.fetch(SECURITY_URL.format(codename[1], arch), dest):
                with lzma.open(dest) as f:
                    text = f.read(SECURITY_MAX_BYTES + 1)
                if len(text) <= SECURITY_MAX_BYTES:
                    fixed = security_versions(text.decode("utf-8", "replace"), names)
        except (OSError, EOFError, http.client.HTTPException, lzma.LZMAError, AptError, self.u.Error) as e:
            log.warning("system: Debian's list of security fixes can't be read: %s", e)
        finally:
            try:
                os.unlink(dest)
            except OSError:
                pass
        for p in found:
            hit = any(self.older(p["from"], v) for v in (fixed or {}).get(p["name"], ()))
            p["security"] = True if p.pop("labelled") or hit else None if fixed is None else False

    def older(self, a, b):
        return subprocess.run(["dpkg", "--compare-versions", a, "lt", b], env=self.env, capture_output=True).returncode == 0

    def list(self):
        found = waiting(self.run("apt-get", "-s", "-o", "Debug::NoLocking=1", "--with-new-pkgs", "upgrade"))
        self.mark_security(found)
        found.sort(key=lambda p: (not p["security"], p["name"]))
        known = all(p["security"] is not None for p in found)
        return {"count": len(found), "security": sum(1 for p in found if p["security"]) if known else None,
                "kernel": any(p["name"].startswith("linux-image-") for p in found),
                "packages": found[:LISTED_MAX], "interrupted": bool(self.run("dpkg", "--audit").strip())}

    def look(self):
        """Refreshes the lists and counts. Returns an exit code; what went wrong is in the file for the GUI."""
        with self.alone():
            self.info(looking=self.u.now())
            try:
                self.refresh()
                d = self.list()
                self.info(**d, checked=self.u.now(), tried=self.u.now(), error=None, looking=None)
                log.info("system: %d updates are waiting, %s of them security fixes", d["count"],
                         "an unknown number" if d["security"] is None else d["security"])
                return 0
            except AptError as e:
                self.info(tried=self.u.now(), error=str(e), looking=None)
                log.warning("system: could not look for updates: %s", e)
                return 1

    def look_when_due(self):
        """The timer's turn."""
        if not self.due():
            return 0
        why = self.u.busy()
        if why:
            log.info("system: not looking for updates now: %s", why)
            return 0
        return self.look()

    # ---- installing
    def install(self, force=False):
        u = self.u
        u.status("checking", message="Looking at what is waiting")
        why = u.busy()
        if why and not force:
            raise u.Error(f"{why}; finish it first, or choose to update anyway")
        st = os.statvfs(u.work_dir)
        if st.f_bavail * st.f_frsize < u.min_free:
            raise u.Error("not enough free space on the memory card")
        try:
            with self.alone():
                self.run("dpkg", "--configure", "-a", timeout=None)     # finishes what a power cut interrupted
                self.refresh()
                before = self.list()
        except AptError as e:
            raise u.Error(str(e)) from None
        n = before["count"]
        u.job.update(target=f"{n} system update{'s' * (n != 1)}" if n else "what an earlier installation left")
        if n:
            u.status("downloading", message="Downloading the updates", percent=0)
            code = self.upgrade()
            # from here on something may have changed: a restart is the sure way to have everything use it
            self.info(restart=self.boot())
            if code:
                why = next((x[3:] for x in reversed(u.lines) if x.startswith("E: ")), f"apt-get stopped with exit code {code}")
                return self.end("failed", f"{why}. Try again; if it keeps failing, make a diagnostics report.")
        u.status("verifying", message="Checking that everything runs", percent=None)
        problem = u.healthy(u.installed())
        try:
            self.run("apt-get", "clean")
            old = OLD_KERNEL.findall(self.run("apt-get", "-s", "autoremove")) if self.appliance else []
            if old:
                u.say("Removing replaced kernels: " + ", ".join(old))
                self.run("apt-get", "-y", *WAIT, "remove", *old, timeout=None)
        except AptError as e:
            u.say(f"Tidying up did not work: {e}")
        if problem:
            return self.end("failed", f"The updates are installed, but {problem}. Restart the box.")
        return self.end("done", "The system is up to date")

    def end(self, state, message):
        try:
            self.info(**self.list(), checked=self.u.now(), error=None, looking=None)
        except AptError as e:
            self.info(error=str(e))
        self.u.say(message)
        self.u.status(state, message=message, percent=None)
        self.u.record("updated" if state == "done" else "failed", message)
        return 0 if state == "done" else 1

    def upgrade(self):
        """Runs apt-get, and passes its output and progress on. Never killed: that would leave half-installed packages."""
        r, w = os.pipe()
        try:
            p = subprocess.Popen(["apt-get", "-y", "-q", "--with-new-pkgs", *KEEP_SETTINGS, *WAIT, "-o",
                                  f"APT::Status-Fd={w}", "-o", "Acquire::Retries=3", "upgrade"], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, pass_fds=(w,), env=self.env,
                                 cwd="/", text=True, errors="replace")
        finally:
            os.close(w)

        def output():
            for line in p.stdout:
                if line.strip():
                    self.u.say(line.strip()[:200])
        t = threading.Thread(target=output, daemon=True)
        t.start()
        last = 0.0
        with open(r, errors="replace") as progress:
            for line in progress:                                   # dlstatus:1:12.5:text  pmstatus:package:45.6:text
                kind, _, rest = line.partition(":")
                m = re.match(r"(.*):(\d+(?:\.\d+)?):", rest)
                if kind not in ("dlstatus", "pmstatus") or not m or time.monotonic() - last < 1:
                    continue
                last, percent = time.monotonic(), min(int(float(m[2])), 100)
                if kind == "dlstatus":
                    self.u.status("downloading", message="Downloading the updates", percent=percent)
                else:
                    self.u.status("installing", message=f"Installing {m[1].partition(':')[0]}", percent=percent)
        code = p.wait()
        t.join(30)
        p.stdout.close()
        return code


def brief(work_dir, boot, now):
    """For every status poll of the GUI: numbers only."""
    from . import updater as up
    d = up.read_json(os.path.join(work_dir, INFO_FILE)) or {}
    out = {k: d.get(k) for k in ("checked", "tried", "count", "security", "kernel", "error", "interrupted")}
    return dict(out, looking=0 <= now - (d.get("looking") or 0) < LOOKING_MAX_S,
                restart=bool(d.get("restart")) and d["restart"] == boot)
