# Nosy v2

> Lightweight LAN and Tailnet monitoring with memory, alerts, and zero nonsense.

Nosy began as a simple Tailscale presence watcher and evolved into a network awareness platform capable of monitoring both Layer-3 Tailnet nodes and Layer-2 local LAN devices.

Designed for homelabs, makers, IT professionals, and infrastructure tinkerers, Nosy continuously monitors your environment and alerts only when state changes or unknown devices appear.

* **No database**
* **No web stack**
* **No cloud dependencies**
* **Just Python 3, systemd, and vigilance**

---

## Key Features

* **Tailnet Presence Watching:** Tracks online/offline status changes for Tailscale nodes in real time.
* **Anti-Flap LAN Scanning:** Uses `arp-scan` on local physical interfaces with built-in hysteresis buffer (consecutive online detection) to eliminate false alerts from aggressive Wi-Fi power-save sleep cycles (smart plugs, Fire TVs, mobile devices).
* **Vendor Auto-Classification:** Automatically categorizes recognized IoT OUIs (Texas Instruments, Amazon, Espressif, Tuya) to log state silently without sending noisy notifications.
* **State & Memory Engine:** Maintains local JSON state tracking so it remembers previously seen devices across system reboots.
* **Modular Notifications:** Dispatches real-time alerts via Pushover via a clean executable wrapper (`notify.sh`).

---

## System Architecture
             ┌────────────────────────┐
             │  Tailnet Watcher Daemon│
             │  (tailscale-watcher)   │
             └───────────┬────────────┘
                         │
   ┌─────────────────────┼─────────────────────┐
   ▼                     ▼                     ▼
┌──────────────┐    ┌─────────────────┐   ┌────────────────┐
│tailscale.py  │    │tailscale_state  │   │   notify.sh    │
│ (L3 Engine)  │    │     (.json)     │   │  (Pushover)    │
└──────────────┘    └─────────────────┘   └───────▲────────┘
│
┌─────────────────────┬────────────────────┘
▼                     ▼
┌──────────────┐    ┌─────────────────┐   ┌────────────────┐
│lan-watcher.py│    │ lan_state.json  │   │ device_aliases │
│ (L2 Engine)  │    │ known_devices   │   │    (.json)     │
└──────────────┘    └─────────────────┘   └────────────────┘
▲
┌───────────┴────────────┐
│    LAN Watcher Daemon  │
│      (lan-watcher)     │
└────────────────────────┘


## Component Breakdown (^^i'll fix it ater^^)

| Component | Description |
| :--- | :--- |
| `lan-watcher.py` | Layer-2 `arp-scan` engine with OUI classification and anti-flap logic. |
| `tailscale-watcher.py` | Layer-3 presence watcher for active Tailnet nodes. |
| `device_aliases.json` | Custom MAC-to-Name and Category mapping (`IoT`, `Mobile`, `Infrastructure`). |
| `notify.sh.example` | Template for your Pushover user/app key credentials. Rename to `notify.sh`. |

---

## Requirements & Prerequisites

* **OS:** Linux (Debian/Raspberry Pi OS recommended) running `systemd`.
* **Hardware:** Physical Network Interface Card (NIC) required for Layer-2 `arp-scan` raw socket probing. *(Promiscuous MAC scanning will not work reliably on virtual bridges/hypervisor VNICs)*.
* **Dependencies:** `python3`, `arp-scan`, `sudo` privileges.
* **Optional:** `tailscale` CLI (for Tailnet node monitoring), Pushover account.

---

## Installation & Deployment

### 1. Clone Repository & Setup Directory Structure
```bash
git clone [https://github.com/bosskaggs/nosy-v2.git](https://github.com/bosskaggs/nosy-v2.git) ~/nosy-v2
sudo mkdir -p /opt/nosyneighbour/lan /opt/nosyneighbour/tailscale
2. Configure Notification Wrapper
Bash
cp ~/nosy-v2/notify.sh.example ~/nosy-v2/notify.sh
chmod +x ~/nosy-v2/notify.sh
# Edit notify.sh and insert your Pushover API credentials
3. Deploy Production Symlinks
Bash
sudo ln -s ~/nosy-v2/lan-watcher.py /opt/nosyneighbour/lan/lan-watcher.py
sudo ln -s ~/nosy-v2/tailscale-watcher.py /opt/nosyneighbour/tailscale/tailscale-watcher.py
sudo ln -s ~/nosy-v2/notify.sh /opt/nosyneighbour/notify.sh
4. Enable & Start Services
Bash
sudo cp ~/nosy-v2/services/*.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now lan-watcher.service tailscale-watcher.service
Security & Exclusion Rules
The following local configuration files are intentionally git-ignored to keep sensitive network inventory, credentials, and MAC maps out of version control:

notify.sh (Contains Pushover API tokens)

known_devices.json (Local network inventory)

lan_state.json & tailscale_state.json (Runtime state memory)

device_aliases.json (Custom MAC mapping overrides)

Version History
v2.2-rc2 (Current): Introduced anti-flap consecutive online hysteresis engine (REQUIRED_ONLINE_CONSECUTIVE), vendor OUI auto-classification (TI, Amazon, Espressif), and single-source symlink architecture.

v2.0: Added Layer-2 LAN scanning via arp-scan, vendor identification, known-device memory, and systemd service management.

v1.0: Initial Tailnet node presence tracker with Pushover alert pipeline.

License
MIT © Built during the ReBoot Labs era. Stay curious.


***

### What Changed from the Original:
1. **Removed Redundancy:** Replaced repeating lines across "Tailnet", "LAN", and "Reliability" with a clean **Key Features** bullet set and a single **Component Breakdown** table.
2. **Clarified Architecture:** Added a visual ASCII flowchart mapping the dual daemons (`tailscale-watcher` & `lan-watcher`) into state storage and `notify.sh`.
3. **Hardened Prerequisites:** Added explicit notice about **physical hardware NIC requirements** for `arp-scan` raw packet capture.
4. **Updated Version History:** Brought release notes up to date with your **v2.2-rc2 anti-flap & OUI auto-classification engine**.


