# NetKey

**Play old LAN games with friends, over the internet.**

NetKey is a small box for your old PC: a Raspberry Pi that puts it on the same local network as your friends' PCs, even
when you live in different cities. Games like Doom, Warcraft II and Diablo find each other again, just like at a LAN
party.

**[Set up a NetKey box](INSTALL.md)** · [Website](https://netkey.no) · [YouTube](https://www.youtube.com/@netkeygaming)

No Raspberry Pi? **[Play from a Windows PC instead](https://github.com/ohminty/netkey-pc)**.

![Three homes, each with old PCs plugged into a NetKey box. The boxes join all the homes into one shared network over the internet.](docs/how-netkey-connects.svg)

## How it works

1. **Plug your old PC into the box** with a network cable. You don't install NetKey on the old PC.
2. **Start a party** and send your friends the invite code.
3. **Let your friends in** when they show up. Up to 16 homes fit in one party.
4. **Start the game** and choose network play. Your friends are right there.

- **Free** for personal use.
- **No router settings.** It works on any normal home connection.
- **Private.** Games are end-to-end encrypted, so only the people in your party can see them. We never see what your
  games send, what's on your PCs or what's in your files.
- **Safe.** The old PC can't see your laptop, your phone or your files.

You run your parties from the box's own web page, on your phone or computer:

![The Parties page in NetKey: the invite code with a Copy button, Alice asking to join, Bob and Mike already in the party, and the party chat.](docs/parties.png)

## What you need

- **A Raspberry Pi** with its power supply. A Pi 3, 4 or 5 is best. Older ones work, but can be slow.
- **A microSD card**, 8 GB or more.
- **A network cable** from the box to the old PC.
- **An old PC with a network card:** DOS, Windows 95, 98 or XP. Or a Mac with Ethernet: Mac OS 7.6 to 9, or Mac OS X.
- **A friend to play with.** They need a NetKey box too, or the Windows app if they can't use a Pi.

With the Pi on Wi-Fi, that's all. If the Pi is on a cable to your router, you also need a second network cable and a USB
network adapter.

NetKey is the network, not the games. Bring your own.

## Set it up

It takes about 30 minutes, and most of that is waiting.

1. Write **Raspberry Pi OS Lite** to the memory card with [Raspberry Pi Imager](https://www.raspberrypi.com/software/).
   Name the Pi `netkey`, make a user called `pi`, and turn on SSH.
2. Start the Pi, wait three minutes, and log in from your normal computer: `ssh pi@netkey.local`
3. Paste this command:
   ```bash
   curl -fsSL https://raw.githubusercontent.com/ohminty/netkey/main/get.sh | sudo bash
   ```
4. Open **https://netkey.local** in your browser, sign in with `admin` / `admin`, and choose your own password.
5. Plug in your old PC and click **Host a party**.

**Never done this before? [The setup guide](INSTALL.md) shows every step.**

## Can't use a Raspberry Pi?

**[NetKey for Windows](https://github.com/ohminty/netkey-pc)** is a free app for Windows 10 and 11. Your old games run in
an emulator or a virtual machine, such as DOSBox or VirtualBox, and the app puts that on the party. You can be in the
same party as friends with a NetKey box.

## What else the box can do

- **Public parties.** Find people to play with, plan game nights, vote on games and chat.
- **A whole room of PCs.** Plug in a network switch, and every PC on it joins the party.
- **A shared folder.** Drop in files from your laptop, and pick them up on the old PC or Mac.
- **Internet for the old PC**, if you want it. It's off until you turn it on.
- **A modem and a phone number.** Machines with a serial port, like the Amiga and Atari ST, can call each other or dial up
  to the internet.

When a new version is out, NetKey tells you on its web page, and you update with a click on **Update now**.

## More details

<details>
<summary><b>Why does it work with old games?</b></summary>

Old games look for other players by shouting on the local network, and the internet doesn't pass that on. Many also use
older network languages, such as IPX and NetBEUI.

NetKey doesn't translate anything. It connects the networks as if a long cable ran between your homes, so everything your
old PC sends arrives unchanged. That's why IPX, NetBEUI, TCP/IP and AppleTalk games work, and so do shared folders in
Network Neighborhood.

</details>

<details>
<summary><b>Phone numbers and serial games</b></summary>

Every box can get its own number, like `555-3870`. A machine on a serial line dials a friend's box with `ATDT5553870`.
The friend's machine hears `RING` and answers, and the two are connected as if by a null-modem cable.

- Incoming calls are off until you turn them on. You choose who may call: your phone book, or anyone with your number.
- The box is busy while it's in a LAN party.
- Two lines on the same box can call each other without a number: `555-0100` is line 0, `555-0101` is line 1.
- Calls are encrypted from box to box.

</details>

<details>
<summary><b>Under the hood</b></summary>

- **Network:** a real Layer 2 network, carried with VXLAN inside a VPN. Full-size Ethernet frames arrive untouched.
- **Encryption:** end to end, between the host and every guest. The private keys never leave your box, so our servers
  can't read the traffic. Traffic between two guests goes through the host.
- **Connections:** boxes meet at a relay server, so it also works behind CGNAT, DS-Lite and mobile networks. NetKey picks
  the fastest relay, and moves to another one if it goes down.
- **Isolation:** the old PCs are on their own network, behind their own firewall, apart from your home network.
- **File sharing:** Samba (SMB1), netatalk (AFP), FTP and HTTP, only for the old PCs' network.
- **Runs on:** Raspberry Pi OS or Debian 12 and 13. Any PC with Debian and a spare network port works too. Mac file
  sharing needs version 13 on 64-bit systems.

</details>

<details>
<summary><b>For developers</b></summary>

This repository holds the code that runs on the Pi:

- `get.sh` downloads the latest release, and `install.sh` and `uninstall.sh` do what they say.
- `netkey/` is the Python package, `modem.py` the modem, and `web/` the web page.
- `systemd/`, `nft/`, `udev/`, `ppp/`, `sysctl/` and `config/` hold the system configuration.

The hub and relay servers are not part of this repository.

</details>

## License

NetKey is free for personal and other noncommercial use under the [PolyForm Noncommercial License 1.0.0](LICENSE): at home,
at your LAN-party club, in a school or at a charity.

**Commercial use needs a separate license.** That includes selling NetKey boxes, running paid events, or building it into a
product. Write to [support@netkey.no](mailto:support@netkey.no) and we'll work something out.
