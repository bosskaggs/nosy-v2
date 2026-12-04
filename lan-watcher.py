#!/usr/bin/env python3
import os
import json
import re
import subprocess
import time

STATE_FILE = "/opt/nosyneighbour/lan/lan_state.json"
KNOWN_FILE = "/opt/nosyneighbour/lan/known_devices.json"
ALIAS_FILE = "/opt/nosyneighbour/lan/device_aliases.json"
NOTIFY_SCRIPT = "/opt/nosyneighbour/notify.sh"

POLL_INTERVAL = 200
OFFLINE_THRESHOLD = 6
REQUIRED_ONLINE_CONSECUTIVE = 2  # Requires 2 consecutive online scans to trigger RECONNECTED alert

def notify(message):
    print(f"\n--- NOTIFICATION ---\n{message}\n--------------------")
    subprocess.run([NOTIFY_SCRIPT, message])

def load_json(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r") as f:
        try:
            return json.load(f)
        except Exception:
            return {}

def save_json(filepath, data):
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

def auto_classify_vendor(vendor):
    v = vendor.lower()
    iot_keywords = ["texas instruments", "amazon", "espressif", "tuya", "shenzhen", "roku", "sonos", "broadlink"]
    if any(k in v for k in iot_keywords):
        return "IoT"
    return "Unknown"

def resolve_identity(mac, ip, vendor, known_entry=None):
    aliases = load_json(ALIAS_FILE)
    known_entry = known_entry or {}
    
    alias_info = aliases.get(mac, {})
    if isinstance(alias_info, dict):
        display_name = alias_info.get("name", known_entry.get("display_name", vendor or mac))
        category = alias_info.get("category", auto_classify_vendor(vendor))
        allow_alerts = alias_info.get("alert", True)
    else:
        display_name = alias_info or known_entry.get("display_name", vendor or mac)
        category = auto_classify_vendor(vendor)
        allow_alerts = True

    return display_name, allow_alerts, category

def scan_lan(known):
    cmd = ["sudo", "/usr/sbin/arp-scan", "--ouifile=/usr/share/arp-scan/ieee-oui.txt", "--localnet"]
    res = subprocess.run(cmd, capture_output=True, text=True)
    
    current = {}
    for line in res.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            ip, mac = parts[0].strip(), parts[1].strip().upper()
            if not re.match(r"^([0-9A-FA-F]{2}:){5}[0-9A-FA-F]{2}$", mac):
                continue
            vendor = parts[2].strip() if len(parts) >= 3 else "Unknown"
            display_name, allow_alerts, category = resolve_identity(mac, ip, vendor, known.get(mac))
            current[mac] = {
                "ip": ip,
                "vendor": vendor,
                "display_name": display_name,
                "allow_alerts": allow_alerts,
                "category": category
            }
    return current

def main():
    print("Nosy LAN watcher v2.2 (Anti-Flap Engine) online.")
    while True:
        try:
            known = load_json(KNOWN_FILE)
            previous = load_json(STATE_FILE)
            current = scan_lan(known)

            # 1. NEW DEVICE DISCOVERY
            for mac, info in current.items():
                if mac not in known:
                    if info["allow_alerts"]:
                        msg = (f"[LAN] NEW DEVICE DISCOVERED\n"
                               f"Name: {info['display_name']}\n"
                               f"IP: {info['ip']}\n"
                               f"Vendor: {info['vendor']}\n"
                               f"MAC: {mac}")
                        notify(msg)
                    known[mac] = info

            state = {}

            # 2. PROCESS ACTIVE/ONLINE DEVICES
            for mac, info in current.items():
                old = previous.get(mac, {})
                was_offline = old.get("online") is False
                prev_consecutive = old.get("consecutive_online", 0)
                current_consecutive = prev_consecutive + 1

                if was_offline and current_consecutive >= REQUIRED_ONLINE_CONSECUTIVE:
                    if info.get("allow_alerts") and info.get("category") != "IoT":
                        notify(f"[LAN] DEVICE RECONNECTED\n"
                               f"Name: {info['display_name']}\n"
                               f"IP: {info['ip']}\n"
                               f"MAC: {mac}")
                    was_offline = False

                state[mac] = {
                    **info,
                    "online": False if was_offline else True,
                    "misses": 0,
                    "consecutive_online": current_consecutive
                }

            # 3. PROCESS MISSING DEVICES
            for mac, old in previous.items():
                if mac in current:
                    continue

                misses = old.get("misses", 0) + 1
                online = old.get("online", True)

                if online and misses >= OFFLINE_THRESHOLD:
                    if old.get("allow_alerts", True) and old.get("category") != "IoT":
                        notify(f"[LAN] DEVICE OFFLINE\n"
                               f"Name: {old.get('display_name', 'Unknown')}\n"
                               f"IP: {old.get('ip', 'Unknown')}\n"
                               f"MAC: {mac}")
                    online = False

                state[mac] = {
                    "ip": old.get("ip"),
                    "vendor": old.get("vendor"),
                    "display_name": old.get("display_name"),
                    "allow_alerts": old.get("allow_alerts", True),
                    "online": online,
                    "misses": misses,
                    "consecutive_online": 0,
                    "category": old.get("category", "Unknown")
                }

            save_json(STATE_FILE, state)
            save_json(KNOWN_FILE, known)

            online_count = len([x for x in state.values() if x.get("online")])
            print(f"Cycle complete. {online_count} online / {len(state)} total.")

        except Exception as e:
            notify(f"LAN watcher error: {e}")

        time.sleep(POLL_INTERVAL)

if __name__ == "__main__":
    main()
EOF
