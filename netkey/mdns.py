"""The box's own name on the home network: NAME.local. avahi announces it; this module looks after three things.

- The name that is really announced: NAME-2.local when another device already uses NAME.local. The GUI shows that one.
- NetKey answers on IPv4 only, so install.sh tells avahi to announce no IPv6 address. avahi then stays silent when a
  computer asks for one, and a Mac waits seconds for an answer before it opens the page. This answers "no IPv6
  address" (an NSEC record, RFC 6762 6.1), over IPv4. A Mac often asks for one kind of address and only a second later
  for the other, so it gets both answers at once (6.2). The IPv4 address itself always comes from avahi, which knows
  whether the name is still ours: a wrong one would make another box think its name is taken.
- avahi keeps NAME-2 until it restarts, also when nobody else uses NAME.local (any more). If nobody has answered to
  NAME.local since this started, the box takes its name back. Once another device answered, it never does: two boxes
  would otherwise swap addresses whenever one of them is off.

Computers ask everyone (the multicast group) or, for a name they have looked up before, this box itself. A second socket
on port 5353 would take the direct questions away from avahi, so this reads copies of both kinds from a raw socket.

Runs in the root LAN daemon, in the main network namespace. Packets come from anyone on the home network: parse() is
strict and only devices on the same subnet get an answer.
"""
import ipaddress
import json
import ctypes
import logging
import re
import select
import socket
import struct
import subprocess
import threading
import time

log = logging.getLogger("netkey")

GROUP, PORT = "224.0.0.251", 5353
AVAHI_CONF = "/etc/avahi/avahi-daemon.conf"
T_A, T_AAAA, T_NSEC = 1, 28, 47
REFRESH_S = 10                          # announced name, interfaces and addresses
ASK_S = 30                              # while the box has another name than its own: is that one in use?
FREE_ASKS = 3                           # nobody answered this many times in a row: take the name back
TTL_S, LEGACY_TTL_S = 120, 10
REPLY_GAP_S = 1.0                       # the same multicast answer at most once a second per interface (RFC 6762 6)
LEGACY_PER_S = 20
IP_PKTINFO = getattr(socket, "IP_PKTINFO", 8)
IP_MULTICAST_ALL, SO_ATTACH_FILTER = 49, 26
# kernel filter for the raw socket: only UDP to port 5353 is copied to us, not the party's tunnel traffic
ONLY_MDNS = ((0xB1, 0, 0, 0), (0x48, 0, 0, 2), (0x15, 0, 1, PORT), (0x06, 0, 0, 0xFFFF), (0x06, 0, 0, 0))


# packets (pure, unit-tested)
def encode_name(name):
    out = b""
    for part in name.split("."):
        raw = part.encode()
        if not 1 <= len(raw) <= 63:
            raise ValueError("invalid name")
        out += bytes([len(raw)]) + raw
    return out + b"\0"


def read_name(data, off):
    """(lower-case name, offset after it). Raises ValueError/IndexError on anything odd."""
    parts, end = [], None
    for _ in range(128):
        n = data[off]
        if n >= 0xC0:
            to = (n & 0x3F) << 8 | data[off + 1]
            end = end or off + 2
            if to >= off:                            # only backwards, so a name can't loop
                raise ValueError("bad pointer")
            off = to
        elif n > 63:
            raise ValueError("bad label")
        elif n:
            raw = data[off + 1:off + 1 + n]
            if len(raw) != n:
                raise ValueError("cut off")
            parts.append(raw.decode("utf-8", "replace").lower())
            off += 1 + n
        else:
            return ".".join(parts), end or off + 1
    raise ValueError("name too long")


def parse(data):
    """{"id", "response", "questions": [(name, type)], "records": [(name, type, ttl, rdata)]}, None when malformed."""
    try:
        ident, flags, qd, an, ns, ar = struct.unpack("!6H", data[:12])
        off, questions, records = 12, [], []
        for _ in range(qd):
            name, off = read_name(data, off)
            rtype, _cls = struct.unpack("!HH", data[off:off + 4])
            off += 4
            questions.append((name, rtype))
        for _ in range(an + ns + ar):
            name, off = read_name(data, off)
            rtype, _cls, ttl, size = struct.unpack("!HHIH", data[off:off + 10])
            off += 10
            if off + size > len(data):
                return None
            records.append((name, rtype, ttl, data[off:off + size]))
            off += size
    except (struct.error, IndexError, ValueError):
        return None
    return {"id": ident, "response": bool(flags & 0x8000), "questions": questions, "records": records}


def udp_payload(packet):
    """(source address, source port, payload) of an IPv4 UDP packet to port 5353, else None."""
    size = (packet[0] & 0x0F) * 4 if packet else 0
    if size < 20 or len(packet) < size + 8 or packet[0] >> 4 != 4 or packet[9] != socket.IPPROTO_UDP:
        return None
    sport, dport, length = struct.unpack("!HHH", packet[size:size + 6])
    if dport != PORT or not 8 <= length <= len(packet) - size:
        return None
    return socket.inet_ntoa(packet[12:16]), sport, packet[size + 8:size + length]


def question(name):
    return struct.pack("!6H", 0, 0, 1, 0, 0, 0) + encode_name(name) + struct.pack("!HH", T_A, 1)


def no_ipv6(name, legacy_id=None):
    """"NAME has an IPv4 address and nothing else". legacy_id: for a simple resolver that asked from another port
    than 5353; it gets an ordinary DNS answer: its own id and question, no answers."""
    enc = encode_name(name)
    bitmap = b"\x00\x01\x40"                         # window 0, one byte, only type 1 (A) set
    legacy = legacy_id is not None
    record = enc + struct.pack("!HHIH", T_NSEC, 1 if legacy else 0x8001, LEGACY_TTL_S if legacy else TTL_S,
                               len(enc) + len(bitmap)) + enc + bitmap
    if legacy:
        return struct.pack("!6H", legacy_id, 0x8400, 1, 0, 1, 0) + enc + struct.pack("!HH", T_AAAA, 1) + record
    return struct.pack("!6H", 0, 0x8400, 0, 1, 0, 0) + record


def avahi_settings(text):
    """What matters here of avahi-daemon.conf: (announces no IPv6 address, someone set a fixed host-name)."""
    kv = {}
    for line in text.splitlines():
        k, eq, v = line.partition("=")
        if eq and not line.lstrip().startswith(("#", ";")):
            kv[k.strip().lower()] = v.strip().lower()
    return kv.get("use-ipv6") == "no" and kv.get("publish-aaaa-on-ipv4") == "no", bool(kv.get("host-name"))


def parse_addrs(text, skip=()):
    """`ip -j -4 addr` -> ({ifindex: [IPv4Interface]} of the networks to answer on, every own address)."""
    nets, own = {}, set()
    try:
        links = json.loads(text or "[]")
    except ValueError:
        return nets, own
    for x in links:
        addrs = [ipaddress.IPv4Interface(f"{a['local']}/{a['prefixlen']}") for a in x.get("addr_info", [])
                 if a.get("family") == "inet"]
        own |= {str(a.ip) for a in addrs}
        flags = x.get("flags", [])
        if addrs and "UP" in flags and "MULTICAST" in flags and "LOOPBACK" not in flags and \
                "POINTOPOINT" not in flags and x.get("ifname") not in skip:
            nets[x["ifindex"]] = addrs
    return nets, own


class NameKeeper:
    def __init__(self, skip=(), conf=AVAHI_CONF):
        self.skip, self.conf = skip, conf
        self.name = None                 # announced, without .local; None while avahi isn't running
        self.host = socket.gethostname().split(".")[0].lower()
        self.silent_v6 = False           # avahi announces no IPv6 address, so say so
        self.fixed = False
        self.nets, self.own = {}, set()
        self.taken_by = None             # the other device that answered to our name
        self.asked = 0                   # unanswered questions for our name, in a row
        self.sock = self.ears = self.thread = None
        self.stopping = False
        self.sent, self.legacy = {}, (0, 0)

    # the outside world
    def run(self, *cmd):
        try:
            return subprocess.run(list(cmd), capture_output=True, text=True, timeout=10, check=False)
        except (OSError, subprocess.TimeoutExpired) as e:
            return subprocess.CompletedProcess(cmd, 1, "", str(e))

    def avahi(self, method, *args):
        # no auto-start: whoever switched avahi off wants it off
        return self.run("busctl", "--system", "--auto-start=no", "call", "org.freedesktop.Avahi", "/",
                        "org.freedesktop.Avahi.Server", method, *args)

    def refresh(self):
        # state 2: running. Before that avahi is still finding out whether the name is free
        running = self.avahi("GetState").stdout.split() == ["i", "2"]
        m = re.fullmatch(r's "([^"]{1,63})"\s*', self.avahi("GetHostName").stdout) if running else None
        name, host = m[1].lower() if m else None, socket.gethostname().split(".")[0].lower()
        if host != self.host or name == host:
            self.taken_by, self.asked = None, 0
        if name != self.name and name:
            log.info("lan: this box is %s.local on the home network%s", name,
                     "" if name == host else f" (its own name is {host})")
        self.name, self.host = name, host
        try:
            with open(self.conf, encoding="utf-8", errors="replace") as f:
                self.silent_v6, self.fixed = avahi_settings(f.read())
        except OSError:
            self.silent_v6, self.fixed = False, True
        self.nets, self.own = parse_addrs(self.run("ip", "-j", "-4", "addr", "show").stdout, self.skip)
        for index in self.nets:
            self.join(index)

    def join(self, index):
        if self.ears:
            try:
                self.ears.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                                     struct.pack("4s4si", socket.inet_aton(GROUP), b"\0" * 4, index))
            except OSError:
                pass                                 # already joined, or the interface just went away

    def open(self):
        self.close()
        # to send from port 5353. Bound to the group, so packets sent to the box itself stay avahi's; it never reads
        self.sock = s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.setsockopt(socket.IPPROTO_IP, IP_MULTICAST_ALL, 0)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
        s.bind((GROUP, PORT))
        self.ears = e = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_UDP)
        code = b"".join(struct.pack("HBBI", *x) for x in ONLY_MDNS)
        buf = ctypes.create_string_buffer(code, len(code))
        e.setsockopt(socket.SOL_SOCKET, SO_ATTACH_FILTER, struct.pack("HP", len(ONLY_MDNS), ctypes.addressof(buf)))
        e.setsockopt(socket.IPPROTO_IP, IP_PKTINFO, 1)
        e.setblocking(False)

    def close(self):
        for s in (self.sock, self.ears):
            if s:
                s.close()
        self.sock = self.ears = None

    def send(self, data, index, to=(GROUP, PORT)):
        info = struct.pack("i4s4s", index, b"\0" * 4, b"\0" * 4)
        try:
            self.sock.sendmsg([data], [(socket.IPPROTO_IP, IP_PKTINFO, info)], 0, to)
        except OSError as e:
            log.debug("lan: mdns: %s", e)

    # what to do with a packet
    def handle(self, data, src, port, index, now):
        addr = ipaddress.IPv4Address(src)
        if not any(addr in a.network for a in self.nets.get(index, ())):
            return
        msg = parse(data)
        if not msg:
            return
        if msg["response"]:
            if port == PORT and src not in self.own:
                self.heard(msg, src)
            return
        if not (self.name and self.silent_v6) or src in self.own:
            return
        fqdn = self.name + ".local"
        asked = {rtype for name, rtype in msg["questions"] if name == fqdn} & {T_A, T_AAAA}
        if not asked:
            return
        if port != PORT:
            if T_AAAA not in asked:
                return                               # avahi answers that one completely
            second, n = self.legacy
            n = n + 1 if second == int(now) else 1
            self.legacy = (int(now), n)
            if n <= LEGACY_PER_S:
                self.send(no_ipv6(fqdn, msg["id"]), index, (src, port))
        elif not any(r[0] == fqdn and r[1] == T_NSEC and r[2] >= TTL_S / 2 for r in msg["records"]) and \
                now - self.sent.get(index, -REPLY_GAP_S) >= REPLY_GAP_S:
            self.sent[index] = now
            self.send(no_ipv6(fqdn), index)
            if T_A not in asked:
                self.send(question(fqdn), index)     # avahi answers it, to everyone

    def heard(self, msg, src):
        """Another device answers to our name: it is taken, and stays so for us."""
        for name, rtype, ttl, rdata in msg["records"]:
            if name == self.host + ".local" and rtype == T_A and ttl and len(rdata) == 4 and \
                    socket.inet_ntoa(rdata) not in self.own:
                if self.name and self.name != self.host and not self.taken_by:
                    log.info("lan: %s.local is used by %s; this box stays %s.local", self.host, src, self.name)
                    self.taken_by = src

    def reclaim_tick(self):
        """Every ASK_S: the box goes by another name than its own. Is that one really in use?"""
        if not self.name or self.name == self.host or self.fixed or self.taken_by or not self.nets:
            self.asked = 0
            return
        if self.asked >= FREE_ASKS:
            self.asked = 0
            log.info("lan: nobody else uses %s.local; this box takes its name back", self.host)
            r = self.avahi("SetHostName", "s", self.host)
            if r.returncode != 0:
                log.warning("lan: avahi kept the name %s: %s", self.name, (r.stderr or "").strip()[:200])
            return
        self.asked += 1
        for index in self.nets:
            self.send(question(self.host + ".local"), index)

    # the thread
    def start(self):
        self.thread = threading.Thread(target=self.loop, name="mdns", daemon=True)
        self.thread.start()

    def stop(self):
        self.stopping = True
        if self.thread:
            self.thread.join(timeout=3)

    def loop(self):
        refresh_at = ask_at = 0.0
        while not self.stopping:
            try:
                now = time.monotonic()
                if not self.ears:
                    self.open()
                if now >= refresh_at:
                    refresh_at = now + REFRESH_S
                    self.refresh()
                if now >= ask_at:
                    ask_at = now + ASK_S
                    self.reclaim_tick()
                if select.select([self.ears], [], [], 1.0)[0]:
                    self.receive()
            except Exception as e:                   # never take the LAN service down with it
                log.warning("lan: mdns: %s", e)
                self.close()
                refresh_at = 0.0                     # join the group again with the new sockets
                time.sleep(REFRESH_S)
        self.close()

    def receive(self):
        packet, ancillary, _flags, _from = self.ears.recvmsg(9100, 64)
        index = next((struct.unpack("i", d[:4])[0] for level, kind, d in ancillary
                      if level == socket.IPPROTO_IP and kind == IP_PKTINFO), None)
        udp = udp_payload(packet)
        if udp:
            src, port, data = udp
            self.handle(data, src, port, index, time.monotonic())

    def status(self):
        return {"name": self.name, "own_name": self.host, "taken_by": self.taken_by}
