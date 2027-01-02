# Set up your NetKey box

From an empty memory card to a LAN party with your friends, in about 20 minutes. Most of that is waiting, and you don't need
any experience: just follow the steps in order.

Two other ways: [set up your own Pi with one command](#the-other-way-your-own-pi-and-one-command), or
[play in an emulator with NetKey for Windows](https://github.com/ohminty/netkey-pc).

## What you need

- **A Raspberry Pi.** A Pi 3, 4 or 5 is best. Older ones work, but can be slow.
- **Its power supply.** Use the official one. Many phone chargers are too weak, and then the Pi restarts by itself.
- **A microSD card**, 8 GB or more.
- **An old PC with a network card:** DOS, Windows 95, 98 or XP. Or a Mac with Ethernet: Mac OS 7.6 to 9, or Mac OS X.
- **Your normal computer**, to write the card.

And cables. That depends on how the Pi gets online, so **pick one now**:

|  | **Wi-Fi** (fewest parts) | **Cable to your router** (steadier) |
|---|---|---|
| Network cables | 1 | 2 |
| USB network adapter ("USB to Ethernet") | Not needed | 1 |
| The old PC plugs into | The Pi's own network socket | The USB network adapter |

**More than one old PC?** Add a network switch, and plug all the old PCs into that. A very old network card may also need a
switch or hub that can do 10 Mbit.

## Step 1: Make the memory card

1. Install **Raspberry Pi Imager** from [raspberrypi.com/software](https://www.raspberrypi.com/software/). It's the free
   program that writes memory cards. Already have it? Update it: you need version 2 or newer.
2. Put the memory card in your computer.
3. Download the **[NetKey card file](https://github.com/ohminty/netkey/releases/latest/download/netkey-card.rpi-imager-manifest)**
   and open it. Raspberry Pi Imager starts.
4. Choose your **Raspberry Pi**, then **NetKey**, then your **memory card**.
5. Write the card. **This erases everything on it**, so check that you picked the right one. Take the card out when the
   Imager says it's done.

> **What's on the card?** A complete system for the Pi: Raspberry Pi OS, with NetKey already on it. The card file itself is
> tiny. It tells the Imager where to get the rest, about 600 MB.

<details>
<summary><b>The card file doesn't open?</b></summary>

1. Go to [Releases](https://github.com/ohminty/netkey/releases/latest) and download the file that ends in `.img.xz`.
2. Open Raspberry Pi Imager and choose your Raspberry Pi.
3. Scroll to the bottom of the list of systems, choose **Use custom**, and pick the file you downloaded.
4. Choose your memory card and write it. If the Imager offers to change settings, skip that.

</details>

## Step 2: Start the box

1. Put the memory card in the Pi.
2. **Using a cable?** Connect the Pi to your **router**, and plug the **USB network adapter** into the Pi.
   **Using Wi-Fi?** Don't connect any network cables yet.
3. Plug in the power and **wait 5 minutes**. An older Pi can need 10. Don't unplug it while it works.

**Have a monitor connected?** It shows how far the setup is, and then the address to open. With a keyboard too, you can do
step 3's Wi-Fi part right there: press **F2**, choose your country and your Wi-Fi, and type its password.

> **What's it doing?** The first time it starts, the box sets itself up and makes its own secret keys. They're made on your
> box and never leave it, and no two boxes have the same ones.

## Step 3: Open NetKey

Follow the list for the way you picked. Both times, your browser warns that the connection isn't private. That's expected,
so let it through: click *Advanced* (in Safari *Show Details*) and then the link that continues.

**With Wi-Fi.** The box doesn't know your Wi-Fi yet, so it makes one of its own for you to join.

1. On your phone or laptop, join the Wi-Fi **NetKey-XXXX**. The password is `netkeyrescue`.
2. Open **http://192.168.4.1** in the browser.
3. Sign in with user name **admin** and password **admin**, and choose your own password.
4. Click **Internet**, pick your home Wi-Fi and type its password. The box joins it, and its own Wi-Fi goes away.
5. Put your phone or laptop back on your home Wi-Fi. From now on, your box is at **https://netkey.local**.

**With a cable.**

1. Open **https://netkey.local** in the browser on your normal computer.
2. Sign in with user name **admin** and password **admin**, and choose your own password.

**Save the command line password.** After you've chosen your own password, NetKey shows another one, for the Pi's command
line. You may never need it, but it's only shown until you click **I have saved it**.

**Last thing, both ways:** click **Settings**, type a **Box name** and click **Save**. It's the name your friends see.

> **Why the warning?** Websites get a certificate from a company that checks who owns the address. Your box only lives in
> your home, so it makes its own, and your browser doesn't know it yet. The connection is encrypted all the same.

## Step 4: Connect your old PC

1. Plug the network cable into the old PC. The other end goes into the Pi's own network socket if the Pi is on Wi-Fi, or
   into the USB network adapter if the Pi is on a cable.
2. Set the old PC to get its network address automatically. In Windows 95 and 98: **Control Panel → Network → TCP/IP →
   Properties → Obtain an IP address automatically**.
3. Many old games also need **IPX**. In the same Network window: **Add → Protocol → Microsoft → IPX/SPX-compatible
   Protocol**. Windows may ask for its CD.
4. Restart the old PC.
5. In NetKey, click **LAN**. Your PC shows up under **Connected PCs** within a minute.

> **What's IPX?** The network language most DOS games and many early Windows games use. Newer games use TCP/IP, the
> language of the internet. NetKey carries both, so having both on the old PC is a good start.

<details>
<summary><b>Using an old Mac?</b></summary>

- Control Panels → **TCP/IP**: connect via **Ethernet**, and configure **Using DHCP Server**.
- For Mac network games, also set Control Panels → **AppleTalk** to **Ethernet**.
- Older Quadras and Power Macs with an AAUI port need a small AAUI-to-Ethernet transceiver.
- Macs from before about 1993 that only have a LocalTalk (printer) port need an Ethernet adapter.

</details>

## Step 5: Play

**To start a party:**

1. Click **Parties**, then **Host a party**.
2. Keep **Private, via the cloud** selected and click **Start party**.
3. Click **Copy** next to the invite code, and send the code to your friends.
4. Click **Approve** when a friend shows up.

**To join a friend's party:**

1. Click **Parties**.
2. Paste the code under **Join with a code** and click **Join**.
3. Wait for your friend to approve you.

Friends with NetKey for Windows use the same code in their app.

Now start the game on your old PCs and choose network play. Your friends are right there.

**No one to play with?** Choose a nickname at the top of the **Parties** page, and join a public party or host your own.

> **How do the games find each other?** An old game shouts *"Anyone here want to play?"* on the local network. NetKey
> carries that shout to every home in the party, and brings the answers back.

## The other way: your own Pi and one command

For those who'd rather look after the system themselves, or use a Debian PC instead of a Raspberry Pi. You get the same NetKey
as on the card. It needs Raspberry Pi OS or Debian, version 12 or 13. Pick a machine that doesn't do anything else, because
NetKey manages its network ports, name and file sharing.

1. **Write Raspberry Pi OS Lite to a memory card** with Raspberry Pi Imager. In its settings:
   - **Hostname:** `netkey`
   - **Username** and **password:** your choice. Write them down.
   - **Wi-Fi:** your Wi-Fi's name and password, unless the Pi will be on a cable.
   - **SSH** (or *Remote access*): **on**, with password login.
2. **Start the Pi** and wait 3 minutes. On a cable, connect it to your router first.
3. **Log in from your normal computer.** Open **Terminal** (Mac) or **PowerShell** (Windows), and type this with your own
   user name instead of `pi`:
   ```
   ssh pi@netkey.local
   ```
   You can't see the password while you type it. That's normal.
4. **Paste this command** and press `Enter`:
   ```bash
   curl -fsSL https://raw.githubusercontent.com/ohminty/netkey/main/get.sh | sudo bash
   ```
   It takes 5 to 15 minutes, or longer on an older Pi. It's done when it says **Done. NetKey is running.**

Then continue from [step 3](#step-3-open-netkey), with the list for a cable. That's also the right one if the Pi is on
Wi-Fi, because it's already online.

- **Another name for the box:** add `-s -- --hostname netkey2` to the end of the command. It's then at
  **https://netkey2.local**.
- **Without the one-line command:** download `netkey-<version>-install.sh` from
  [Releases](https://github.com/ohminty/netkey/releases), copy it to the Pi and run it with `sudo bash`.
- **In a virtual machine:** give it a second network adapter, bridged to the network your old PCs are on.
- **On 64-bit Debian 12 (Bookworm)** there's no Mac file sharing, because that system doesn't have the program for it.

## Everyday use

**Updating:** NetKey tells you on its web page when a new version is out. Click **Update now** and confirm. The box does the
rest and keeps all your settings. If the new version doesn't start properly, the box goes back to the old one by itself.

**Updating the Pi's system:** the box looks for updates of Raspberry Pi OS once a day. When security updates are waiting, the
Dashboard says so. Click **Review** and then **Install now**, and don't unplug the box while it works. It asks you to restart
it afterwards.

**Using the command line** on a box made from the card: press **F12** on a keyboard connected to the box, or type
`ssh pi@netkey.local` on another computer. The user is **pi**, with the password NetKey showed you.

**Turning it off:** don't just pull the plug, that can damage the memory card. Go to **Settings → Power**, click **Shut
down** and confirm. Unplug the Pi when its green light has stopped blinking. To turn it on again, plug it back in.

**More you can do:**

- **Put the old PC online:** on the **LAN** page, turn on **Share my internet with the LAN**.
- **Share files:** put files in on the **Fileshare** page. Windows PCs find them in **Network Neighborhood** as `NETKEY`.
  Macs connect to `10.99.0.1` in the **Chooser** under **AppleShare → Server IP Address**. DOS PCs can use FTP.
- **Call a friend's machine** over a serial cable: on the **Modem** page, click **Get a number** and turn on **Allow incoming
  calls**. Dial with `ATDT5553870` and answer with `ATA`.

## If something goes wrong

**Setting up the box**

| Problem | What to do |
|---|---|
| **The browser can't open `netkey.local`** | Wait a few minutes and try again. Your computer must be on the same network as the box, not on a guest Wi-Fi, and a VPN on it must be off. Still nothing? Find the box in your router's list of devices and use its address, for example `https://192.168.1.23`. |
| **There's no Wi-Fi called NetKey-XXXX** | Give it 10 minutes after you plugged in the power. A Pi 1 or 2 has no Wi-Fi. You can also use a cable for the setup: connect the Pi to your router, open `https://netkey.local`, pick your Wi-Fi on the **Internet** page, and then move the cable to the old PC. |
| **Nothing works after 15 minutes** | Unplug the Pi, put the card in your computer and look for `netkey-setup-failed.txt`. If it's there, send it to [support@netkey.no](mailto:support@netkey.no). If not, write the card again. |
| **`netkey.local` opens another box** | You have two boxes at home. The second one is at **https://netkey-2.local**, and its sign-in page shows its own address. |
| **The Pi restarts or drops out** | The power supply is probably too weak. Use the official one and a short cable. |
| **You forgot your NetKey password** | Turn off the Pi and put the card in your computer. Make an empty file called `netkey-reset.txt` on the drive named `bootfs`, and start the Pi with the card again. The login is **admin** / **admin**, and the box makes a new command line password. |
| **The box lost its Wi-Fi** | After 5 minutes it makes its own Wi-Fi again, **NetKey-XXXX**. Join it as in step 3 and pick the right network. |

**Playing**

| Problem | What to do |
|---|---|
| **The old PC doesn't show up** | Check the cable and that the network card's light is on, then restart the old PC. |
| **You're stuck waiting for the host** | The host must click **Approve** on their Parties page. |
| **The game doesn't find anyone** | Every PC must use the same protocol, IPX or TCP/IP, and the game must be set to network play. With IPX, every PC also needs the same *frame type*. NetKey's Dashboard warns you if they're mixed. |
| **A call says `BUSY`** | The other box is in a call or a party, has do not disturb on, or only takes calls from its phone book. |
| **A call says `NO CARRIER` right away** | The number doesn't exist, or that box is offline or doesn't take calls. |

**If you used the command**

| Problem | What to do |
|---|---|
| **`ssh` can't find `netkey.local`** | Wait a minute and try again. Or use the Pi's address from your router, for example `ssh pi@192.168.1.23`. |
| **"Host key verification failed"** | You've set up the card again. Type `ssh-keygen -R netkey.local` and log in again. |
| **The install stopped with an error** | Check that the Pi is online, then paste the command again. Running it twice is safe. |
| **"dpkg was interrupted"** | Type `sudo dpkg --configure -a`, wait until it's done, then paste the command again. |
| **You forgot your NetKey password** | Log in with `ssh` and type `sudo netkey-passreset`. |
| **You want a health report, or to remove NetKey** | `sudo /opt/netkey/diagnose.sh`, or `sudo /opt/netkey/uninstall.sh`. Add `--purge-config` to delete the settings too. |

Still stuck? Write to [support@netkey.no](mailto:support@netkey.no) and tell us what NetKey's **Dashboard** page says.
