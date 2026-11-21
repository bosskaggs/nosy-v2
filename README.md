Nosy v2
Lightweight LAN and Tailnet monitoring with memory, alerts, and zero nonsense.

Nosy began as a simple Tailscale presence watcher and evolved into a network awareness platform capable of monitoring both Tailnet nodes and local LAN devices.

Designed for homelabs, makers, IT professionals, and infrastructure tinkerers, Nosy continuously watches your environment and alerts only when something new appears.

No database.

No web stack.

No cloud dependency.

Just Python, systemd, and vigilance.

Features
Tailnet Monitoring
Monitors Tailscale node status
Detects node online events
Detects node offline events
Alerts using Pushover
Persists state across reboots
LAN Monitoring
Scans local network using arp-scan
Resolves hostnames when available
Identifies device vendors from MAC OUIs
Maintains known device memory
Detects previously unseen devices
Sends real-time Pushover notifications
Reliability
systemd managed
Automatic startup on boot
Reboot persistent
JSON state tracking
Zero external databases
Architecture
Tailnet

tailscale-watcher.py

tailscale_state.json

Pushover

LAN

lan-watcher.py

known_devices.json

lan_state.json

Pushover

Components
tailscale-watcher.py
Monitors Tailscale node presence and reports status changes.

lan-watcher.py
Monitors LAN devices and identifies new arrivals.

notify.sh
Notification handler.

Not included in repository.

A template is provided as:

notify.sh.example

Requirements
Python 3
systemd
arp-scan
Tailscale (optional)
Pushover account
Installation
Clone repository.

Install requirements.

Deploy service files:

services/tailscale-watcher.service
services/lan-watcher.service
Copy:

notify.sh.example
to:

notify.sh
and insert your own Pushover credentials.

Enable services:

sudo systemctl enable tailscale-watcher
sudo systemctl enable lan-watcher
Start services:

sudo systemctl start tailscale-watcher
sudo systemctl start lan-watcher
Security
The following files are intentionally excluded from source control:

notify.sh
known_devices.json
lan_state.json
tailscale_state.json
These files may contain environment-specific data, credentials, or network inventory information.

Design Philosophy
Nosy is intentionally small.

It exists to answer a simple question:

"What changed?"

Alert fatigue is the enemy.

Nosy remembers what it has already seen and only speaks when something deserves attention.

Version History
v1
Tailnet monitoring
Pushover integration
v2
LAN monitoring
Hostname discovery
Vendor discovery
Known device memory
systemd deployment
Reboot persistence
License
MIT

Built during the ReBoot Labs era.

Stay curious.
