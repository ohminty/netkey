# NetKey

**Play old LAN games with friends, over the internet.**

Plug your old PC into a NetKey box, and it's on the same local network as your friends' PCs, even when you live in
different cities. Games like Doom, Warcraft II and Diablo find each other again, just like at a LAN party.

The box is a Raspberry Pi with the NetKey memory card in it. You make the card yourself: it's a free download, and there
are no commands to type.

**[Make your NetKey card](INSTALL.md)** · [Website](https://netkey.no) · [YouTube](https://www.youtube.com/@netkeygaming)

![Three homes, each with old PCs plugged into a NetKey box. The boxes join all the homes into one shared network over the internet.](docs/how-netkey-connects.svg)

## A game night with NetKey

1. **Plug your old PC into the box** with a network cable. There's nothing to install on the old PC.
2. **Start a party** and send your friends the invite code.
3. **Let your friends in** when they show up. Up to 16 homes fit in one party.
4. **Start the game** and choose network play. Your friends are right there.

You run it all from the box's own web page, on your phone or computer:

![The Parties page in NetKey: the invite code with a Copy button, Alice asking to join, Bob and Mike already in the party, and the party chat.](docs/parties.png)

- **Free** for personal use.
- **No router settings.** It works on any normal home connection.
- **Private.** Games are end-to-end encrypted, so only the people in your party can see them.
- **Safe.** The old PC can't see your laptop, your phone or your files.

## Three ways to get it

They all meet in the same party, so you and your friends can each choose your own.

|  | Choose this if |
|---|---|
| **[1. The NetKey card](#1-the-netkey-card)** (recommended) | You have a real old PC and want the easy way: write one memory card, put it in a Raspberry Pi, done. |
| **[2. Your own Pi, one command](#2-your-own-pi-one-command)** | You'd rather set up and look after the Pi's system yourself. |
| **[3. NetKey for Windows](#3-netkey-for-windows)** | You play in an emulator, such as DOSBox or VirtualBox. |

### 1. The NetKey card

It takes about 20 minutes, and most of that is waiting.

1. Install [Raspberry Pi Imager](https://www.raspberrypi.com/software/) on your normal computer. It's the free program that
   writes memory cards.
2. Download the **[NetKey card file](https://github.com/ohminty/netkey/releases/latest/download/netkey-card.rpi-imager-manifest)**
   and open it. The Imager starts with NetKey in its list. Choose your Pi, NetKey and your memory card, and write it.
3. Put the card in the Pi, plug in the power and give it 5 minutes. The box then makes its own Wi-Fi.
4. On your phone, join **NetKey-XXXX** with the password `netkeyrescue`, and open **http://192.168.4.1**. Sign in with
   `admin` / `admin`, choose your own password, and pick your home Wi-Fi.
5. Plug your old PC into the Pi's network socket, open **https://netkey.local** and click **Host a party**.

**[The setup guide](INSTALL.md) shows every step**, and how to use a cable to your router instead of Wi-Fi.

### 2. Your own Pi, one command

Log in to a Raspberry Pi with Raspberry Pi OS, or a PC with Debian 12 or 13, and paste this:

```bash
curl -fsSL https://raw.githubusercontent.com/ohminty/netkey/main/get.sh | sudo bash
```

You get the same NetKey as on the card. Pick a machine that doesn't do anything else, because NetKey manages its network
ports and file sharing. [Step by step](INSTALL.md#the-other-way-your-own-pi-and-one-command).

### 3. NetKey for Windows

**[NetKey for Windows](https://github.com/ohminty/netkey-pc)** is a free app for Windows 10 and 11 that puts your emulator or
virtual machine on the party. It works with DOSBox, VirtualBox, VMware and 86Box, and no Raspberry Pi is needed.

## What you need for a box

- **A Raspberry Pi** with its power supply. A Pi 3, 4 or 5 is best. Older ones work, but can be slow.
- **A microSD card**, 8 GB or more.
- **A network cable** from the box to the old PC.
- **An old PC with a network card:** DOS, Windows 95, 98 or XP. Or a Mac with Ethernet: Mac OS 7.6 to 9, or Mac OS X.
- **A friend to play with**, who has NetKey too.

NetKey is the network, not the games. Bring your own.

## What else the box can do

- **Public parties.** Find people to play with, plan game nights, vote on games and chat.
- **A whole room of PCs.** Plug in a network switch, and every PC on it joins the party.
- **A shared folder.** Drop in files from your laptop, and pick them up on the old PC or Mac.
- **Internet for the old PC**, if you want it. It's off until you turn it on.
- **A modem and a phone number.** Machines with a serial port, like the Amiga and Atari ST, can call each other or dial up
  to the internet.
- **Updates with one click**, for NetKey and for the Pi's own system. The web page tells you when there are any, and
  nothing installs without your OK.

## Why does it work with old games?

Old games look for other players by shouting on the local network: *"Anyone here want to play?"* The internet doesn't pass
that on, and many games speak older network languages too, such as IPX and NetBEUI.

NetKey doesn't translate anything. It connects the networks as if a long cable ran between your homes, so everything your
old PC sends arrives unchanged. That's why IPX, NetBEUI, TCP/IP and AppleTalk games work, and so do shared folders in
Network Neighborhood.

## More details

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
- **The card:** Raspberry Pi OS Lite with NetKey on top, for every Raspberry Pi from the 1 to the 5. Each box makes its own
  keys and its own command line password the first time it starts, so none are on the card. SSH is on, for your home
  network only: the old PCs and your party guests can't reach it.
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
