"""The screen of a NetKey card: a progress bar while the box starts, then the address to open in a browser.

Only the ready-made memory card starts this (netkey-console.service in the image), on the first virtual terminal. F2
chooses a Wi-Fi network, F12 goes to the command line on the second terminal. It runs before most of the system does, so
it uses nothing but Python itself and runs as a plain script, without the rest of this package. After an update it starts
the new version of itself.

Everything comes from files other parts of NetKey write anyway:
  /run/netkey-image/log                the installer's output during the first start of a card (firstboot.sh)
  /run/netkey-lan/status.json          the announced name
  /run/netkey-lan/net.json             addresses, Wi-Fi, and the box's own Wi-Fi with its password
  /run/netkey-lan/party.json           the LAN service's answers: it does the Wi-Fi work that F2 asks for
  /var/lib/netkey-update/status.json   a running update
  /var/lib/netkey/shell-login.json     the command line password the box made, until the web page has shown it

  python3 console.py [--tty /dev/tty1] [--root /]
  python3 console.py --font /dev/tty2          only gives that terminal the font that suits the monitor
"""
import fcntl
import json
import os
import re
import select
import signal
import socket
import struct
import subprocess
import sys
import termios
import time

# The Linux console has 16 colours, of which 8 work with every font. They are NetKey's own here.
SURFACE, RED, GREEN, AMBER, DARK, MUTED, TRACK, WHITE = range(8)
PALETTE = ("12161b", "f2555d", "3ddc84", "f5a524", "03170b", "8a95a1", "2aa862", "e7edf3")
# Console fonts (width, height), largest first
FONTS = ((16, 32, "Lat15-TerminusBold32x16"), (14, 28, "Lat15-TerminusBold28x14"),
         (12, 24, "Lat15-TerminusBold24x12"), (10, 20, "Lat15-TerminusBold20x10"), (8, 16, "Lat15-TerminusBold16"))
COLOURS = "".join(f"\x1b]P{i:X}{c}" for i, c in enumerate(PALETTE))
LETTERS = {"N": ("#..#", "##.#", "#.##", "#..#", "#..#"), "E": ("####", "#...", "###.", "#...", "####"),
           "T": ("####", ".##.", ".##.", ".##.", ".##."), "K": ("#..#", "#.#.", "##..", "#.#.", "#..#"),
           "Y": ("#..#", "#..#", ".##.", ".##.", ".##.")}
# The installer's steps (the start of its "==> ..." lines): what the screen says, and about how long it takes
STEPS = (("Installing NetKey", "Starting the setup", 1), ("Checking system", "Checking the system", 1),
         ("Packages", "Checking the software on the card", 4),
         ("Migrating", "Moving the settings of an older version", 2),
         ("USB serial adapters", "Looking for USB serial adapters", 2), ("Service account", "Creating the service account", 1),
         ("Shared folder", "Creating the shared folder", 1), ("Files", "Copying the NetKey files", 12),
         ("Name on the local network", "Giving the box its name", 1),
         ("Web GUI certificate", "Creating the box's own certificate", 2),
         ("Dial-in users", "Creating the sign-in", 5), ("Validating", "Checking the installation", 12),
         ("Announcing", "Announcing the box on your network", 8), ("Enabling", "Starting NetKey", 30),
         ("Done", "Almost ready", 6))
BEFORE_SETUP_S = 30         # first start: from power-on until the installer runs
START_S = 45                # a normal start, until this box has measured its own
SLOW_AFTER_S = 600          # a normal start that takes longer than this has a problem
STALE_S = 30                # the LAN service writes its status every few seconds
UPDATING = ("queued", "checking", "downloading", "installing", "verifying", "rolling_back")
REPAINT_S = 20
VT_ACTIVATE = 0x5606        # linux/vt.h
IDLE_S = 300                # F2 goes back to the main screen when nobody presses a key
# What the Linux console sends for the keys used here
KEYS = {b"\x1b[[B": "F2", b"\x1b[24~": "F12", b"\x1b[A": "UP", b"\x1b[B": "DOWN", b"\x1b[5~": "PGUP", b"\x1b[6~": "PGDN",
        b"\x1b[1~": "HOME", b"\x1b[4~": "END", b"\x1b": "ESC", b"\r": "ENTER", b"\n": "ENTER", b"\x7f": "BACK", b"\b": "BACK"}
KEY = re.compile(rb"\x1b\[\[[A-E]|\x1b\[[0-9;]*[A-Za-z~]|\x1bO[A-Za-z]|[\xc2\xc3][\x80-\xbf]|[\x00-\xff]")
# The keyboard that people in a country use (X names, with a variant after the colon). All others get the American one: it
# types plain letters, which the usual keyboards for other alphabets don't.
KEYBOARDS = {c: layout for layout, countries in {
    "gb": "GB GG JE IM GI", "ie": "IE", "no": "NO SJ", "dk": "DK GL", "fo": "FO", "se": "SE", "fi": "FI AX", "is": "IS",
    "de": "DE", "at": "AT", "ch": "CH LI", "ch:fr": "LU", "fr": "FR MC GP MQ GF RE YT PM BL MF NC PF WF", "be": "BE",
    "es": "ES AD", "latam": "AR BO CL CO CR CU DO EC SV GT HN MX NI PA PY PE UY VE", "pt": "PT AO MZ CV", "br": "BR",
    "it": "IT SM VA", "pl": "PL", "cz": "CZ", "sk": "SK", "hu": "HU", "ro": "RO", "si": "SI", "hr": "HR", "ba": "BA",
    "rs:latin": "RS", "me": "ME", "al": "AL", "ee": "EE", "lv": "LV", "tr": "TR", "mt": "MT", "jp": "JP"}.items()
    for c in countries.split()}
IMAGE_KEYBOARD = "gb"       # Raspberry Pi OS's own


def read(path, limit=262144):
    """Some of these folders belong to services that are not root, so this never follows a link and never waits."""
    try:
        with open(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
            return (f.read(limit) or b"").decode("utf-8", "replace")
    except OSError:
        return ""


def read_json(path):
    try:
        d = json.loads(read(path) or "null")
    except ValueError:
        d = None
    return d if isinstance(d, dict) else {}


def printable(c):
    return " " <= c <= "~" or "\xa1" <= c <= "\xff" and c != "\xad"


def clean(text):
    """Only characters that the fonts have: names of Wi-Fi networks and the like come from outside and must not steer the
    terminal."""
    return "".join(c if printable(c) else "?" for c in str(text))


def parse_keys(data):
    """Names from KEYS, and typed characters."""
    out = []
    for b in KEY.findall(data):
        c = KEYS.get(b) or b.decode("utf-8", "replace")
        if b in KEYS or len(c) == 1 and printable(c):
            out.append(c)
    return out


def wrap(text, width):
    lines = [""]
    for word in text.split():
        if lines[-1] and len(lines[-1]) + 1 + len(word) > width:
            lines.append("")
        lines[-1] = f"{lines[-1]} {word}".strip()
    return lines


def best_font(width, height):
    """The font for a monitor of this many pixels, as (name, doubled): 80 x 25 to 50 rows of characters that fill the
    monitor without a black strip at its edge. Doubled is for 4K."""
    fits = []
    for times in (2, 1):
        for cw, ch, name in FONTS:
            cols, rows = width // (cw * times), height // (ch * times)
            if cols >= 80 and rows >= 25:
                strips = width % (cw * times) + height % (ch * times)
                fits.append((rows > 50, strips, times == 2, -ch, name))
    if fits:
        _, _, doubled, _, name = min(fits)
        return name, doubled


def set_font(tty):
    """Gives a terminal the font that suits the connected monitor, and returns the monitor's size (None: no monitor)."""
    try:
        fb = tuple(int(x) for x in read("/sys/class/graphics/fb0/virtual_size").strip().split(","))
        font = best_font(*fb)
    except (ValueError, TypeError):
        return None
    if font:
        try:
            subprocess.run(["setfont", *["-d"] * font[1], "-C", tty, font[0]], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
        except (OSError, subprocess.SubprocessError):
            pass
    return fb


def last_step(text):
    """Index in STEPS of the last "==> ..." line in an installer's output, or None."""
    for line in reversed(text.splitlines()):
        at = line.replace("\x1b[1m", "").replace("\x1b[0m", "")
        if at.startswith("==> "):
            return next((i for i, s in enumerate(STEPS) if at[4:].startswith(s[0])), None)
    return None


def easing(t, expected):
    """0..1 after t seconds of something that takes about `expected`: three quarters by then, and it keeps creeping on
    when it takes much longer."""
    return 1 - 1 / (1 + 3 * max(t, 0) / max(expected, 0.1))


class Box:
    """What there is to show, read from files below root (another folder in the tests)."""
    def __init__(self, root="/", clock=time.monotonic):
        self.root, self.clock = root, clock
        self.seen = {}
        self.step = self.step_since = None
        self.was_ready = False
        self.setup_until = None                          # first start: when to stop waiting for the web page
        self.expected = START_S
        try:
            self.expected = min(max(float(read(self.path("var/lib/netkey-image/start-seconds"))), 10), SLOW_AFTER_S)
        except ValueError:
            pass

    def path(self, p):
        return os.path.join(self.root, p)

    def unchanged_for(self, key, value, at_start=0.0):
        """Seconds since this value last changed. Not by the time in the files: a Pi has no clock of its own, and its
        time jumps when it finds the internet. at_start: how old the first value counts as."""
        if key not in self.seen:
            self.seen[key] = value, self.clock() - at_start
        elif self.seen[key][0] != value:
            self.seen[key] = value, self.clock()
        return self.clock() - self.seen[key][1]

    def about(self):
        ver = read(self.path("opt/netkey/VERSION")).strip() or next(
            (x[7:] for x in read(self.path("usr/local/lib/netkey-image/image-info")).splitlines()
             if x.startswith("NETKEY=")), "")
        model = read(self.path("proc/device-tree/model")).strip("\0\n ") or "Raspberry Pi"
        kb = next((int(x.split()[1]) for x in read(self.path("proc/meminfo")).splitlines()
                   if x.startswith("MemTotal:")), 0)
        mb = next((s for s in (256, 512, 1024, 2048, 3072, 4096, 8192, 16384) if kb / 1024 <= s), 0)
        mem = f"{mb // 1024} GB" if mb >= 1024 else f"{mb} MB"
        cores = os.cpu_count() or 1
        return f"NetKey Appliance {ver}".strip(), model, f"{cores} processor core{'s' * (cores > 1)}, {mem} memory"

    def web_port(self):
        import tomllib
        try:
            return int(tomllib.loads(read(self.path("etc/netkey/config.toml")))["web"]["port"])
        except (ValueError, KeyError, TypeError):
            return 443

    def web_up(self):
        """Something listens on the web port. Read from the kernel's list: connecting would fill the web log."""
        want = f":{self.web_port():04X}"
        for table in ("proc/net/tcp", "proc/net/tcp6"):
            for line in read(self.path(table), 1 << 20).splitlines()[1:]:
                f = line.split()
                if len(f) > 3 and f[3] == "0A" and f[1].endswith(want):
                    return True
        return False

    def login(self):
        """Signing in at the command line: None when no account can, or (user name, password). Both are empty unless the
        box made the password and nobody knows it yet: after the web login was changed, the web page has shown it."""
        hashes = {f[0]: f[1] for f in (x.split(":") for x in read(self.path("etc/shadow")).splitlines())
                  if len(f) > 1 and f[1][:1] == "$"}
        if not hashes:
            return None
        made = read_json(self.path("var/lib/netkey-image/shell-account.json"))
        for p in ("var/lib/netkey-image/shell-login.json", "var/lib/netkey/shell-login.json"):
            d = read_json(self.path(p))
            user, password = str(d.get("user")), str(d.get("password"))
            if not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", user) or not re.fullmatch(r"[a-z]{8,20}", password):
                continue
            if made.get("user") == user and made.get("hash") and hashes.get(user) == made["hash"]:
                return (user, password) if d.get("screen", True) else ("", "")
            if p.startswith("var/lib/netkey/"):         # someone has changed it since: what it says is wrong now
                try:
                    os.unlink(self.path(p))
                except OSError:
                    pass
        return "", ""

    # ---- progress
    def progress(self, step, before):
        """Progress through STEPS after `before` seconds of something else; counts on inside the current step."""
        now = self.clock()
        if step != self.step:
            self.step, self.step_since = step, now
        weights = [s[2] for s in STEPS]
        total = before + sum(weights)
        if step is None:
            return before * easing(now, before) / total
        return (before + sum(weights[:step]) + weights[step] * easing(now - self.step_since, weights[step])) / total

    def view(self):
        """What the screen should say now: (kind, dict). Kinds: start, ready, trouble."""
        done = os.path.exists(self.path("var/lib/netkey-image/done"))
        if not done and os.path.isdir(self.path("usr/local/lib/netkey-image")):
            self.setup_until = self.clock() + 300
            return self.first_start()
        if done and not os.path.exists(self.path("opt/netkey/modem.py")):
            return "trouble", {"title": "NetKey is not installed on this box", "text": [
                "It was removed. Write the memory card again to get it back."]}
        job = read_json(self.path("var/lib/netkey-update/status.json"))
        if self.unchanged_for("job", job.get("updated"), at_start=1e9) < 900 and job.get("state") in UPDATING:
            return self.update(job)                     # not one that a power cut ended before this start
        net, t = read_json(self.path("run/netkey-lan/net.json")), self.clock()
        fresh = bool(net.get("updated")) and \
            self.unchanged_for("net", net["updated"]) < (300 if self.was_ready else STALE_S)
        if (fresh or t > SLOW_AFTER_S) and self.web_up():
            return "ready", dict(self.addresses(net if fresh else {"uplink_ok": True}), setup=fresh and bool(
                net.get("wifi_available")))
        if self.setup_until and t < self.setup_until:
            return self.first_start()
        if self.was_ready:
            return "start", {"title": "NetKey is starting again", "text": [], "step": "Starting NetKey", "done": None}
        if t > SLOW_AFTER_S:
            return "trouble", {"title": "NetKey has not started", "text": [
                "Restart the box: unplug the power, wait ten seconds and plug it in again.",
                "Still not working? Write to support@netkey.no"]}
        step = "Starting NetKey" if os.path.isdir(self.path("run/netkey-lan")) else \
            "Connecting to the network" if os.path.isdir(self.path("run/NetworkManager")) else "Starting the system"
        return "start", {"title": "NetKey is starting", "text": [], "step": step,
                         "done": 0.97 * easing(t, self.expected)}

    def first_start(self):
        text = read(self.path("run/netkey-image/log"))
        failed = list(re.finditer(r"NetKey: setup failed \(try (\d+) of (\d+)\)", text))
        if failed and failed[-1][1] == failed[-1][2]:
            return "trouble", {"title": "The setup did not finish", "text": [
                "Unplug the power, wait ten seconds and plug it in again: the box then tries once more.",
                "Still not working? Put the memory card in a computer and send the file netkey-setup-failed.txt "
                "to support@netkey.no"]}
        step = last_step(text)
        return "start", {"title": "Setting up this box for the first time",
                         "text": ["This takes a few minutes, and only happens once.", "Don't unplug the box."],
                         "step": STEPS[step][1] if step is not None else "Preparing the memory card",
                         "done": self.progress(step, BEFORE_SETUP_S)}

    def update(self, job):
        if job.get("kind") == "system":
            start, size = {"downloading": (.03, .27), "installing": (.3, .65), "verifying": (.97, 0)}.get(job.get("state"), (0, 0))
            percent = job.get("percent")
            return "start", {"title": "Updating the system", "text": ["Don't unplug the box."],
                             "step": str(job.get("message") or ""),
                             "done": start + size * (percent if isinstance(percent, (int, float)) else 0) / 100}
        step = last_step("\n".join(str(x) for x in job.get("log") or []))
        if step is None:                                # a long step has pushed its title out of the log's last lines
            step = self.step
        back = job.get("state") == "rolling_back"
        return "start", {"title": f"Going back to NetKey {job.get('from')}" if back else
                         f"Updating to NetKey {job.get('target')}", "text": ["Don't unplug the box."],
                         "step": STEPS[step][1] if step is not None else "Downloading the update",
                         "done": None if back else self.progress(step, 10)}

    # ---- addresses
    def addresses(self, net):
        name = (read_json(self.path("run/netkey-lan/status.json")).get("lan_name") or {}).get("name") or \
            socket.gethostname()
        eth, wifi, spot = (net.get(k) or {} for k in ("ethernet", "wifi", "hotspot"))
        ips = []
        if eth.get("ip") and eth.get("role") in ("uplink", "management"):
            ips.append((eth["ip"], "network cable"))
        if spot.get("state") == "on":
            if not ips:
                return {"wifi": spot.get("ssid"), "password": spot.get("password"),
                        "url": f"http://{spot.get('address')}/"}
        elif wifi.get("ip"):
            ips.append((wifi["ip"], f"Wi-Fi {wifi['ssid']}" if wifi.get("ssid") else "Wi-Fi"))
        if net.get("mode") == "wifi":
            ips.reverse()                                       # its own connection first, then a cable that is still in
        if not ips and net.get("uplink_ok"):
            ips = [(ip, "") for ip in [self.own_ip()] if ip]
        if not ips:
            left = None
            if spot.get("enabled") and isinstance(net.get("uplink_lost_for"), (int, float)):
                left = max(0, spot.get("after_s", 0) - net["uplink_lost_for"] - self.unchanged_for("net", net.get("updated")))
            return {"wait": left if spot.get("enabled") else "never", "ssid": spot.get("ssid")}
        port = self.web_port()
        tail = "/" if port == 443 else f":{port}/"
        return {"urls": [(f"https://{name}.local{tail}", "")] + [(f"https://{ip}{tail}", how) for ip, how in ips],
                "spare_cable": net.get("mode") == "wifi" and eth.get("role") == "management" and bool(wifi.get("ip"))}

    # ---- F2
    def network(self):
        return read_json(self.path("run/netkey-lan/net.json"))

    def ask(self, cmd, **values):
        """Hands the LAN service a command, as the web page does, and returns its id. The folder belongs to the web page's
        user, so this follows no link in it."""
        name, flags = f"{time.time():.6f}-{os.urandom(3).hex()}", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        state = os.open(self.path("var/lib/netkey"), flags)
        try:
            folder = os.open("party-cmd", flags, dir_fd=state)
        finally:
            os.close(state)
        try:
            fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=folder)
            with open(fd, "w") as f:
                json.dump(dict(values, cmd=cmd, id=name), f)
            os.rename(name, name + ".json", src_dir_fd=folder, dst_dir_fd=folder)
        finally:
            os.close(folder)
        return name

    def answer(self, name):
        results = read_json(self.path("run/netkey-lan/party.json")).get("results") or []
        return next((r for r in results if r.get("id") == name), None)

    def countries(self):
        """[(code, name)] by name, from the system's own list."""
        rows = (x.split("\t") for x in read(self.path("usr/share/zoneinfo/iso3166.tab")).splitlines() if x[:1] != "#")
        names = {r[0]: r[1] for r in rows if len(r) > 1 and re.fullmatch("[A-Z]{2}", r[0])}
        names.update({"GB": "United Kingdom"} if "GB" in names else {})
        return sorted(names.items(), key=lambda x: x[1].casefold())

    def set_keyboard(self, country, tty="/dev/tty1"):
        """The keyboard of a country, now and after a restart. Takes a second, or ten on the first Pi."""
        layout, _, variant = KEYBOARDS.get(country, "us").partition(":")
        path, text = self.path("etc/default/keyboard"), read(self.path("etc/default/keyboard"))
        new = text
        for key, value in (("XKBLAYOUT", layout), ("XKBVARIANT", variant)):
            new = re.sub(rf"^{key}=.*$", f'{key}="{value}"', new, flags=re.M)
        try:
            if new != text:
                with open(path + ".new", "w") as f:
                    f.write(new)
                os.chmod(path + ".new", 0o644)
                os.replace(path + ".new", path)
                if self.root == "/":
                    with open(tty, "r+b", buffering=0) as t:
                        subprocess.run(["setupcon", "--save", "-k", "--force"], stdin=t, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, timeout=60)
            with open(self.path("var/lib/netkey-image/keyboard"), "w") as f:
                f.write(country + "\n")
        except (OSError, subprocess.SubprocessError):
            pass

    def match_keyboard(self):
        """The country can also come from the web page. Leaves a keyboard alone that someone has set in another way."""
        country = str((self.network().get("wifi") or {}).get("country") or "")
        last = read(self.path("var/lib/netkey-image/keyboard")).strip()
        if not re.fullmatch("[A-Z]{2}", country) or country == last or not os.path.isdir(self.path("var/lib/netkey-image")):
            return
        now = re.search(r'^XKBLAYOUT="?([a-z]+)"?$', read(self.path("etc/default/keyboard")), re.M)
        ours = KEYBOARDS.get(last, "us").partition(":")[0] if last else IMAGE_KEYBOARD
        if now and now[1] == ours:
            self.set_keyboard(country)
        else:
            try:
                with open(self.path("var/lib/netkey-image/keyboard"), "w") as f:
                    f.write(country + "\n")
            except OSError:
                pass

    @staticmethod
    def own_ip():
        """The address of the default route. Connecting a UDP socket sends nothing."""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("192.0.2.1", 9))
                return s.getsockname()[0]
        except OSError:
            return None

    def started(self):
        """The box is ready: remember how long a normal start takes here (a small write, and only when it changed)."""
        t, folder = self.clock(), self.path("var/lib/netkey-image")
        if self.was_ready or self.setup_until:
            return
        if os.path.isdir(folder) and abs(t - self.expected) > self.expected / 4:
            try:
                with open(os.path.join(folder, "start-seconds"), "w") as f:
                    f.write(f"{t:.0f}\n")
            except OSError:
                pass


class Setup:
    """F2: a Wi-Fi network for the box, chosen with its own keyboard. The LAN service does the work, as for the web page."""
    def __init__(self, box):
        self.box, self.clock = box, box.clock
        self.country = str((box.network().get("wifi") or {}).get("country") or "")
        self.countries = box.countries()
        self.nets, self.net, self.at, self.text, self.note = [], None, 0, "", ""
        self.job = self.until = None
        self.closed, self.used = False, self.clock()
        if self.country in dict(self.countries):
            self.look()
        else:
            self.choose_country()

    # ---- where it is: country, keyboard, scan, list, name, password, join
    def go(self, stage, note=""):
        self.stage, self.text, self.note = stage, "", note

    def choose_country(self):
        self.go("country")
        self.at = next((i for i, c in enumerate(self.countries) if c[0] == self.country), 0)

    def start(self, stage, seconds, cmd, **values):
        self.go(stage)
        try:
            self.job, self.until = self.box.ask(cmd, country=self.country, **values), self.clock() + seconds
        except OSError:
            self.job, self.until = "", 0

    def look(self):
        self.start("scan", 120, "wifi_scan", pause=True)

    def join(self, password=""):
        self.start("join", 180, "wifi_connect", ssid=self.net["ssid"], password=password, use=True)

    @property
    def busy(self):
        return self.stage in ("keyboard", "scan", "join")

    def rows(self):
        """What the list offers: networks as dicts, and three other things as text."""
        return [*self.nets, "again", "name", "country"]

    def tick(self):
        """Once every round, after the screen has shown where it is."""
        if self.stage == "keyboard":
            self.box.set_keyboard(self.country)
            self.look()
        elif self.busy:
            got = self.box.answer(self.job)
            if got is None and self.clock() > self.until:
                got = {"ok": False, "message": "NetKey did not answer. Try again."}
            if got is not None:
                self.used = self.clock()
                (self.looked if self.stage == "scan" else self.joined)(bool(got.get("ok")), str(got.get("message")))
        elif self.clock() - self.used > IDLE_S:
            self.closed = True

    def looked(self, ok, message):
        net = self.box.network()
        own = (net.get("hotspot") or {}).get("ssid")
        saved = {k.get("ssid") for k in (net.get("wifi") or {}).get("known") or []}
        found = (net.get("scan") or {}).get("networks") or [] if ok else []
        self.nets = [dict(n, saved=n["ssid"] in saved) for n in found if n.get("ssid") and n["ssid"] != own]
        self.at = 0
        self.go("list", message if not ok else "" if self.nets else "No Wi-Fi network found.")

    def joined(self, ok, message):
        if ok:
            self.closed = True
            return
        ssid = self.net["ssid"]
        if "Secrets were required" in message or "802-11-wireless-security" in message:
            message = "The box could not connect. Is the password right?"
        elif "No network with SSID" in message or "could not be found" in message:
            message = f"There is no network called {ssid} in range."
        elif "imeout" in message:
            message = f"{ssid} did not answer. The password may be wrong, or the signal too weak."
        self.go("password" if self.net.get("secure") else "list", message)

    def key(self, k):
        self.used = self.clock()
        if self.busy:
            if k == "ESC" and self.stage == "scan":
                self.closed = True
            return
        if self.stage in ("country", "list"):
            rows = self.countries if self.stage == "country" else self.rows()
            step = {"UP": -1, "DOWN": 1, "PGUP": -10, "PGDN": 10, "HOME": -len(rows), "END": len(rows)}.get(k)
            if step:
                self.at, self.text = min(max(self.at + step, 0), len(rows) - 1), ""
            elif k == "ENTER" and rows:
                self.note = ""
                self.chosen(rows[self.at])
            elif k == "ESC":
                if self.stage == "country" and self.nets:
                    self.go("list")
                    self.at = 0
                else:
                    self.closed = True
            elif self.stage == "country" and len(k) == 1:           # typing goes to a name
                for text in (self.text + k, k):
                    hit = next((i for i, c in enumerate(rows) if c[1].casefold().startswith(text.casefold())), None)
                    if hit is not None:
                        self.at, self.text = hit, text
                        break
        elif k == "ESC":
            self.go("list")
        elif k == "BACK":
            self.text = self.text[:-1]
        elif k == "ENTER":
            self.entered()
        elif len(k) == 1 and len((self.text + k).encode()) <= (32 if self.stage == "name" else 63):
            self.text += k

    def chosen(self, row):
        if self.stage == "country":
            self.country = row[0]
            self.go("keyboard")
        elif row == "again":
            self.look()
        elif row == "name":
            self.go("name")
        elif row == "country":
            self.choose_country()
        elif row.get("in_use"):
            self.closed = True
        else:
            self.net = row
            if row.get("secure") and not row["saved"]:
                self.go("password")
            else:
                self.join()

    def entered(self):
        if self.stage == "name":
            if self.text.strip():
                self.net = {"ssid": self.text, "secure": True, "typed": True}
                self.go("password")
        elif len(self.text) >= 8 or not self.text and (self.net.get("typed") or self.net.get("saved")):
            self.join(self.text)
        else:
            self.note = "A Wi-Fi password has at least 8 characters."

    def page(self):
        """What to draw: title, and either a list (rows, at), a field to type in, or what it is busy with."""
        name, back = dict(self.countries).get(self.country, self.country), "Esc: back"
        ssid = self.net["ssid"] if self.net else ""
        page = {"note": self.note}
        if self.stage == "country":
            return dict(page, title="Which country is the box in?", at=self.at, rows=[(c[1], "") for c in self.countries],
                        text="This sets the Wi-Fi channels and the keyboard.",
                        keys=f"Arrow keys or first letters: choose   Enter: next   {back}")
        if self.stage == "list":
            rows = [(n["ssid"], "  ".join([*["connected"] * bool(n.get("in_use")), *["saved"] * (
                n["saved"] and not n.get("in_use")), *["open"] * (not n.get("secure")), f"{n.get('signal', 0):3}%"]))
                for n in self.nets]
            return dict(page, title="Choose a Wi-Fi network", at=self.at, text="", rows=[
                *rows, ("Look again", ""), ("Another network: type its name", ""), (f"Country and keyboard: {name}", "")],
                keys=f"Arrow keys: choose   Enter: connect   {back}")
        if self.stage == "name":
            return dict(page, title="Type the name of the network", text="Capital and small letters count.",
                        field=self.text, keys=f"Enter: next   {back}")
        if self.stage == "password":
            return dict(page, title=f"Password for {ssid}", field=self.text, text="Leave it empty if the network has none."
                        if self.net.get("typed") else "You see what you type. Wrong signs? Go back and change the keyboard.",
                        keys=f"Enter: connect   {back}")
        return dict(page, title="Wi-Fi", text="", keys=back if self.stage == "scan" else "", busy={
            "keyboard": f"Setting the keyboard for {name}", "scan": "Looking for Wi-Fi networks",
            "join": f"Connecting to {ssid}"}[self.stage], hint="This can take up to a minute." * (self.stage == "join"))


class Frame:
    """One screenful of characters with colours."""
    def __init__(self, w, h, half=None):
        self.w, self.h = w, h
        self.half = h // 2 if half is None else half
        self.rows = [[(" ", DARK, SURFACE if y < self.half else GREEN)] * w for y in range(h)]

    def put(self, y, x, text, fg, bg=None):
        if 0 <= y < self.h:
            for i, c in enumerate(clean(text), x):
                if 0 <= i < self.w:
                    self.rows[y][i] = (c, fg, self.rows[y][i][2] if bg is None else bg)

    def center(self, y, text, fg, bg=None):
        self.put(y, (self.w - len(text)) // 2, text, fg, bg)

    def logo(self, y):
        x = (self.w - 58) // 2
        for n, letter in enumerate("NETKEY"):
            for dy, bits in enumerate(LETTERS[letter]):
                for dx, bit in enumerate(bits):
                    if bit == "#":
                        self.put(y + dy, x + n * 10 + dx * 2, "  ", WHITE, GREEN if n < 3 else WHITE)

    def row(self, y):
        """The characters of a row with the control codes for its colours."""
        out, now = [f"\x1b[{y + 1};1H"], None
        for c, fg, bg in self.rows[y]:
            if (fg, bg) != now:
                now = (fg, bg)
                out.append(f"\x1b[0;3{fg};4{bg}m")
            out.append(c)
        return "".join(out)

    def text(self):
        return "\n".join("".join(c for c, _, _ in r).rstrip() for r in self.rows)


def draw(w, h, about, kind, d, login=None, dots=0):
    f = Frame(w, h)
    top = f.half
    big = top >= 12 and w >= 64
    y = (top - 9) // 2 if big else max((top - 3) // 2, 0)
    if big:
        f.logo(y)
        y += 6
    for i, line in enumerate(about):
        f.center(y + i, line, WHITE if i == 0 else MUTED)
    width = min(w - 6, 76)
    roomy = h - top >= 18                             # an empty line between the addresses
    y = top + max((h - top - 14) // 3, 1)

    def paragraph(y, text):
        for line in wrap(text, width):
            f.center(y, line, DARK)
            y += 1
        return y

    def fields(y, rows):                              # what to type, as light text on dark, with a label before it
        rows = [[clean(x or "") for x in r] for r in rows]
        left, mid, right = (max(len(r[i]) for r in rows) for i in range(3))
        x = max((w - left - mid - right - 4 - 2 * bool(left) - 2 * bool(right)) // 2, 0)
        for label, value, note in rows:
            f.put(y, x + left - len(label), label, DARK)
            f.put(y, x + left + 2 * bool(left), f"  {value:{mid}}  ", WHITE, SURFACE)
            f.put(y, x + left + 2 * bool(left) + mid + 6, note, DARK)
            y += 1 + roomy
        return y

    if kind != "start" and login:
        f.put(h - 2, w - 3 - 17, "F12: command line", DARK)
    if kind == "ready" and d.get("setup"):
        f.put(h - 2, w - 3 - 9 - 20 * bool(login), "F2: Wi-Fi", DARK)
    if kind != "start" and login:
        if login[1]:
            x = 3
            for label, value in (("Command line (F12, SSH):  User", login[0]), ("  Password", login[1])):
                f.put(h - 4 + (not roomy), x, label, DARK)
                f.put(h - 4 + (not roomy), x + len(label) + 1, f"  {value}  ", WHITE, SURFACE)
                x += len(label) + len(value) + 5

    if kind in ("start", "trouble"):
        f.center(y, d["title"], DARK)
        y += 2
        for t in d["text"]:
            y = paragraph(y, t)
        if kind == "start":
            x, bar = 3, w - 6
            f.put(h - 4, x, d["step"] + "." * (dots if d["step"] and d["done"] != 1 else 0), DARK)
            if d["done"] is not None:
                done = min(max(d["done"], 0), 1)
                f.put(h - 4, w - 3 - 4, f"{int(done * 100):3}%", DARK)
                f.put(h - 2, x, " " * bar, DARK, TRACK)
                f.put(h - 2, x, " " * round(bar * done), DARK, SURFACE)
        return f
    if d.get("urls"):
        y = paragraph(y, "Open this address in a browser, on a device in the same network:")
        y += roomy or not d.get("spare_cable")          # a small screen needs that line further down
        y = fields(y, [("" if i == 0 else "or", url, how) for i, (url, how) in enumerate(d["urls"])])
        y = paragraph(y + (not roomy), "Your browser warns about the certificate at first: choose to continue.")
        y = paragraph(y, "First sign-in: admin / admin")
        if d.get("spare_cable"):
            paragraph(y + roomy, "The box is on Wi-Fi now. Move its cable from the router to your old PC.")
    elif d.get("wifi"):
        y = paragraph(y, "This box has no network yet. Join its own Wi-Fi with a phone or computer,")
        y = paragraph(y, "then open the address in a browser:") + 1
        y = fields(y, [("Wi-Fi", d["wifi"], ""), ("Password", d["password"], ""), ("Address", d["url"], "")])
        paragraph(y + (not roomy), "Or press F2 on the box's keyboard. A network cable works too.")
    else:
        y = paragraph(y, "This box has no network yet.") + 1
        if d.get("setup"):
            y = paragraph(y, "Press F2 to choose your Wi-Fi. A network cable from your router works too.") + 1
        if d["wait"] == "never":
            if not d.get("setup"):
                paragraph(y, "Connect it to your router with a network cable.")
        else:
            left = d["wait"]
            when = "soon" if left is None else "now" if left < 1 else f"in {left:.0f} second{'s' * (round(left) != 1)}" if left < 100 \
                else f"in {left / 60:.0f} minutes"
            paragraph(y, f"No keyboard? The box opens its own Wi-Fi {when}{': ' + clean(d['ssid']) if d.get('ssid') else ''}.")
    f.put(h - 2, 3, "Restart or shut down: web page, Settings", DARK)
    return f


def draw_setup(w, h, page, dots=0):
    """The pages behind F2: a title on dark, and below it what to choose or type."""
    f = Frame(w, h, min(5, h // 4))
    f.center(f.half // 2, clean(page["title"]), WHITE)
    width, y = min(w - 6, 72), f.half + 1
    x = (w - width) // 2
    for text in (page["note"], page["text"]):
        for line in wrap(text, width) if text else []:
            f.center(y, clean(line), DARK)
            y += 1
        y += bool(text)
    f.put(h - 2, 3, page["keys"], DARK)
    if "rows" in page:
        rows, at, n = page["rows"], page["at"], max(h - 3 - y, 1)
        first = min(max(at - n // 2, 0), max(len(rows) - n, 0))
        for i, (name, info) in enumerate(rows[first:first + n], first):
            fg, bg = (WHITE, SURFACE) if i == at else (DARK, GREEN)
            f.put(y, x, " " * width, fg, bg)
            f.put(y, x + 2, name[:width - 4], fg, bg)
            f.put(y, x + width - 2 - len(info), info, fg, bg)
            y += 1
        f.put(h - 2, w - 3 - 10, f"{at + 1} of {len(rows)}".rjust(10), DARK)
    elif "field" in page:
        f.put(y, x, " " * width, WHITE, SURFACE)
        f.put(y, x + 2, page["field"] + "_", WHITE, SURFACE)
    else:
        f.center(y + 2, clean(page["busy"]) + "." * dots + " " * (3 - dots), DARK)
        f.center(y + 4, page["hint"], DARK)
    return f


class Screen:
    """The terminal: size, font, colours, and only the rows that changed."""
    def __init__(self, path):
        self.path, self.fd, self.shown, self.painted, self.font = path, None, [], 0.0, None
        self.open()

    def open(self):
        """Again when the system hung the terminal up, which it does once during the first start of a card."""
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        self.fd = os.open(self.path, os.O_RDWR | os.O_NOCTTY)
        self.quiet_keys()
        self.shown = []
        os.write(self.fd, COLOURS.encode())             # first: a new font paints the edges of the screen

    def quiet_keys(self):
        """Typed keys must not show up, and Ctrl+S must not stop the screen. Every key comes through at once."""
        try:
            t = termios.tcgetattr(self.fd)
            t[0] &= ~termios.IXON
            t[3] &= ~(termios.ECHO | termios.ICANON | termios.ISIG)
            termios.tcsetattr(self.fd, termios.TCSANOW, t)
        except termios.error:
            pass

    def keys(self, seconds):
        """Waits this long, or until someone presses a key. Returns what parse_keys() makes of it."""
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            try:
                if not select.select([self.fd], [], [], left)[0]:
                    break
                got = os.read(self.fd, 4096)
                while got.endswith((b"\x1b", b"\x1b[", b"\x1b[[")) and select.select([self.fd], [], [], .05)[0]:
                    got += os.read(self.fd, 4096)        # the rest of a longer key
            except OSError:
                got = b""
            if keys := parse_keys(got):
                return keys
            if not got:                                 # hung up: show() opens it again
                time.sleep(min(left, 1))
        return []

    def switch(self, number):
        """To another terminal. The system starts a login prompt there when it has none."""
        try:
            fcntl.ioctl(self.fd, VT_ACTIVATE, number)
        except OSError:
            pass

    def size(self):
        for last in (False, True):
            try:
                h, w = struct.unpack("HHHH", fcntl.ioctl(self.fd, termios.TIOCGWINSZ, b"\0" * 8))[:2]
                return (w or 80, h or 25)
            except OSError:
                if last:
                    raise
                self.open()

    def fit_font(self):
        """A font that suits the connected screen; again when the screen, or someone else, changed it."""
        if self.font == (read("/sys/class/graphics/fb0/virtual_size"), self.size()):
            return
        if set_font(self.path):
            self.shown = []
        self.font = (read("/sys/class/graphics/fb0/virtual_size"), self.size())

    def write(self, text):
        data = text.encode("utf-8", "replace")
        while data:
            data = data[os.write(self.fd, data):]

    def show(self, frame, now):
        out = []
        if frame.h != len(self.shown) or now - self.painted > REPAINT_S:      # also heals what others wrote
            out.append(COLOURS + "\x1b%@\x1b[?25l\x1b[?7l\x1b[9;0]")
            self.shown, self.painted = [None] * frame.h, now
            self.quiet_keys()
        out += [frame.row(y) for y in range(frame.h) if frame.rows[y] != self.shown[y]]
        if out:
            out.append("\x1b[1;1H\x1b[0;35;40m")          # where the kernel's last words would go
            try:
                self.write("".join(out))
            except OSError:
                return self.open()                      # the next round paints everything
        self.shown = frame.rows


def code():
    """The file to run and its age: the installed one, which updates replace, or the copy on the memory card."""
    for path in ("/opt/netkey/netkey/console.py", os.path.abspath(__file__)):
        try:
            return path, os.stat(path).st_mtime_ns
        except OSError:
            pass


def main(argv):
    if argv[:1] == ["--font"]:
        return set_font(argv[1])
    opts, running = dict(zip(argv[::2], argv[1::2])), (os.path.abspath(__file__), code()[1])
    box, screen = Box(opts.get("--root", "/")), Screen(opts.get("--tty", "/dev/tty1"))

    def stop(*_):
        raise SystemExit
    signal.signal(signal.SIGTERM, stop)
    about, shown, title, dots = None, 0.0, None, 0        # dots: a long step must not look like a frozen box
    setup = None
    try:
        while True:
            kind, d = box.view()
            screen.fit_font()
            now = time.monotonic()
            if kind == "ready" and title is not None and shown < 1:
                box.started()
                kind, d, shown = "start", dict(last, step="Ready", done=1), 1.0       # the bar gets to its end
                wait = 1
            elif kind == "start":
                if d["title"] != title:
                    title, shown = d["title"], 0.0
                if d["done"] is not None:
                    shown = d["done"] = max(shown, min(d["done"], 0.99))
                last, wait = d, 1
            else:
                box.was_ready, title, wait = box.was_ready or kind == "ready", None, 5
                if isinstance(d.get("wait"), (int, float)):             # seconds are counting down
                    wait = 1
                if kind == "ready" and "--root" not in opts and code() != running:       # updated: run the new one
                    os.execv(sys.executable, [sys.executable, "-I", "-B", code()[0], *argv])
            if about is None or kind != "start":
                about = box.about()
            dots = (dots + 1) % 4
            login = box.login() if kind != "start" else None
            if kind != "ready":
                setup = None
            if setup:
                screen.show(draw_setup(*screen.size(), setup.page(), dots), now)
                wait = 0.1 if setup.stage == "keyboard" else 1 if setup.busy else 5
            else:
                screen.show(draw(*screen.size(), about, kind, d, login, dots), now)
                if kind == "ready":
                    box.match_keyboard()
            for key in screen.keys(wait):
                if key == "F12" and login:
                    screen.switch(2)
                elif setup and not setup.closed:
                    setup.key(key)
                elif key == "F2" and kind == "ready" and d.get("setup"):
                    setup = Setup(box)
            if setup:
                setup.tick()
                if setup.closed:
                    setup = None
    except SystemExit:
        d = {"title": "NetKey is stopping", "text": [
            "Before you unplug the box, wait until its green light has stopped blinking."], "step": "", "done": None}
        screen.show(draw(*screen.size(), about or box.about(), "start", d), time.monotonic())


if __name__ == "__main__":
    main(sys.argv[1:])
