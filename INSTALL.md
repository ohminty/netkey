# Set up a NetKey box

From an empty memory card to a LAN party with your friends. No experience needed: just follow the steps in order.

It takes about 30 minutes, and most of that is waiting. One command installs NetKey, and you can copy and paste it.

Can't use a Raspberry Pi? [Play from a Windows PC instead](https://github.com/ohminty/netkey-pc).

## What you need

- **A Raspberry Pi.** A Pi 3, 4 or 5 is best. Older ones work, but can be slow.
- **Its power supply.** Use the official one. Many phone chargers are too weak, and then the Pi restarts by itself.
- **A microSD card**, 8 GB or more.
- **An old PC with a network card:** DOS, Windows 95, 98 or XP. Or a Mac with Ethernet: Mac OS 7.6 to 9, or Mac OS X.
- **Your normal computer**, Windows or Mac, to set things up.

You also need cables. That depends on how the Pi gets online, so **pick one**:

|  | **Wi-Fi** (fewest parts) | **Cable to your router** (steadier) |
|---|---|---|
| Network cables | 1 | 2 |
| USB network adapter ("USB to Ethernet") | Not needed | 1 |
| The old PC plugs into | The Pi's own network socket | The USB network adapter |

**More than one old PC?** Add a network switch, and plug all the old PCs into that. A very old network card may also need a
switch or hub that can do 10 Mbit.

## Step 1: Prepare the memory card

1. On your normal computer, install **Raspberry Pi Imager** from
   [raspberrypi.com/software](https://www.raspberrypi.com/software/), and put the memory card in.
2. Open Raspberry Pi Imager and choose:
   - **Device:** your Raspberry Pi.
   - **Operating system:** *Raspberry Pi OS (other)*, then **Raspberry Pi OS Lite**. Take the 64-bit one if it's offered.
   - **Storage:** your memory card.
3. It then asks for some settings. Fill in these:
   - **Hostname:** `netkey`
   - **Username:** `pi`
   - **Password:** choose one and write it down. You need it in step 3.
   - **Wi-Fi:** your Wi-Fi's name and password. Skip this if the Pi will be on a cable.
   - **SSH** (or *Remote access*): turn it **on**, with **password** login.
4. Write the card. **This erases everything on it.** Take it out when the Imager says it's done.

## Step 2: Start the Pi

1. Put the memory card in the Pi.
2. On a cable? Connect the Pi to your **router**, and plug the **USB network adapter** into the Pi. On Wi-Fi, skip this.
3. Plug in the power and **wait 3 minutes**.

## Step 3: Log in to the Pi

You do this from your normal computer, in a text window.

1. Open the text window:
   - **Mac:** press `Cmd` + `Space`, type **Terminal** and press `Enter`.
   - **Windows:** right-click the Start button and choose **Terminal** or **Windows PowerShell**.
2. Type this and press `Enter`:
   ```
   ssh pi@netkey.local
   ```
3. If it asks *"Are you sure you want to continue connecting?"*, type `yes` and press `Enter`.
4. Type the password from step 1 and press `Enter`. **You can't see the password while you type it.** That's normal.

You're in when you see something like `pi@netkey:~ $`.

## Step 4: Install NetKey

Copy this line, paste it into the text window and press `Enter`:

```bash
curl -fsSL https://raw.githubusercontent.com/ohminty/netkey/main/get.sh | sudo bash
```

If it asks for a password, use the one from step 1.

Lots of text scrolls past. This takes **5 to 15 minutes**, or longer on an older Pi. You can close
the window when it says **Done. NetKey is running.**

## Step 5: Open NetKey

1. On your normal computer, open **https://netkey.local** in your web browser.
2. The browser warns that the connection isn't private. That's expected, because your box made its own certificate. Let it
   through once:
   - **Chrome or Edge:** *Advanced*, then *Continue to netkey.local*.
   - **Safari:** *Show Details*, then *visit this website*.
   - **Firefox:** *Advanced*, then *Accept the Risk and Continue*.
3. Sign in with user name **admin** and password **admin**. NetKey then asks you to choose your own password.
4. Click **Settings**, type a **Box name** and click **Save**. This is the name your friends see.

## Step 6: Connect your old PC

1. Plug the network cable into the old PC. The other end goes into the Pi's own network socket if the Pi is on Wi-Fi, or
   into the USB network adapter if the Pi is on a cable.
2. Set the old PC to get its network address automatically. In Windows 95 and 98: **Control Panel → Network → TCP/IP →
   Properties → Obtain an IP address automatically**.
3. Many old games also need **IPX**. In the same Network window: **Add → Protocol → Microsoft → IPX/SPX-compatible
   Protocol**. Windows may ask for its CD.
4. Restart the old PC.
5. In NetKey, click **LAN**. Your PC shows up under **Connected PCs** within a minute.

<details>
<summary><b>Using an old Mac?</b></summary>

- Control Panels → **TCP/IP**: connect via **Ethernet**, and configure **Using DHCP Server**.
- For Mac network games, also set Control Panels → **AppleTalk** to **Ethernet**.
- Older Quadras and Power Macs with an AAUI port need a small AAUI-to-Ethernet transceiver.
- Macs from before about 1993 that only have a LocalTalk (printer) port need an Ethernet adapter.

</details>

## Step 7: Play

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

## Updating NetKey

NetKey tells you on its web page when a new version is out. Click **Update now** and confirm. The box does
the rest and keeps all your settings. If the new version doesn't start properly, the box goes back to the old one by itself.

You can also paste the command from step 4 again.

## Turning it off

Don't just pull the plug: that can damage the memory card. Go to **Settings → Power**, click **Shut down** and confirm.
Unplug the Pi when its green light has stopped blinking. To turn it on again, plug it back in.

**Restart** is in the same place.

## More you can do

- **Put the old PC online:** on the **LAN** page, turn on **Share my internet with the LAN**.
- **Share files:** put files in on the **Fileshare** page. Windows PCs find them in **Network Neighborhood** as `NETKEY`.
  Macs connect to `10.99.0.1` in the **Chooser** under **AppleShare → Server IP Address**. DOS PCs can use FTP.
- **Call a friend's machine** over a serial cable: on the **Modem** page, click **Get a number** and turn on **Allow incoming
  calls**. Dial with `ATDT5553870` and answer with `ATA`.

## If something goes wrong

| Problem | What to do |
|---|---|
| **`ssh` can't find `netkey.local`** | Wait a minute and try again. Still nothing? Find the Pi's address in your router's list of devices, and use that instead, for example `ssh pi@192.168.1.23`. |
| **The browser can't open `netkey.local`** | Use the Pi's address from your router, for example `https://192.168.1.23`. Your computer must be on the same network as the Pi, not on a guest Wi-Fi, and a VPN on it must be off. |
| **`netkey.local` opens another box** | Two boxes have the same name. The second one is at **https://netkey-2.local**; its sign-in page shows its own address. To give it a name of its own, see *Two boxes in one home* below. |
| **"Host key verification failed"** | You've set up the card again. Type `ssh-keygen -R netkey.local` and log in again. |
| **The install stopped with an error** | Check that the Pi is online, then paste the command again. Running it twice is safe. |
| **"dpkg was interrupted"** during the install | Type `sudo dpkg --configure -a`, wait until it's done, then paste the install command again. |
| **The Pi restarts or drops out** | The power supply is probably too weak. Use the official one and a short cable. |
| **The old PC doesn't show up** | Check the cable and that the network card's light is on, then restart the old PC. |
| **You're stuck waiting for the host** | The host must click **Approve** on their Parties page. |
| **The game doesn't find anyone** | Every PC must use the same protocol, IPX or TCP/IP, and the game must be set to network play. With IPX, every PC also needs the same *frame type*. NetKey's Dashboard warns you if they're mixed. |
| **A call says `BUSY`** | The other box is in a call or a party, has do not disturb on, or only takes calls from its phone book. |
| **A call says `NO CARRIER` right away** | The number doesn't exist, or that box is offline or doesn't take calls. |
| **You forgot your NetKey password** | Log in as in step 3 and type `sudo netkey-passreset`. The login is **admin** / **admin** again. |
| **The Pi lost its Wi-Fi** | After 5 minutes it makes its own Wi-Fi, **NetKey-XXXX**, with the password `netkeyrescue`. Connect to it and open **http://192.168.4.1**. |

Still stuck? Write to [support@netkey.no](mailto:support@netkey.no) and tell us what NetKey's **Dashboard** page says.

## For the technically curious

- **Two boxes in one home:** give the second one its own name by adding `-s -- --hostname netkey2` to the end of the install
  command. It's then at **https://netkey2.local**.
- **Health report:** `sudo /opt/netkey/diagnose.sh` shows network ports, services and party status.
- **Remove NetKey:** `sudo /opt/netkey/uninstall.sh`. Add `--purge-config` to delete the settings too.
- **Install without the one-line command:** download `netkey-<version>-install.sh` from
  [Releases](https://github.com/ohminty/netkey/releases), copy it to the Pi and run it with `sudo bash`.
- **Works on:** Raspberry Pi OS or Debian 12 and 13, 32 or 64 bit. Any PC with Debian and a spare network port will do.
  On 64-bit Debian 12 (Bookworm) there's no Mac file sharing, because that system doesn't have the program for it.
