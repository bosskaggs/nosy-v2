#!/usr/bin/env python3

import json
import os
import re
import subprocess
import time

STATE_FILE = "/opt/nosyneighbour/lan/lan_state.json"
KNOWN_FILE = "/opt/nosyneighbour/lan/known_devices.json"
ALIAS_FILE = "/opt/nosyneighbour/lan/device_aliases.json"
NOTIFY_SCRIPT = "/opt/nosyneighbour/notify.sh"

# 200s poll * 6 misses = 20-minute offline buffer (reduces sleep/scan blips)
POLL_INTERVAL = 200
OFFLINE_THRESHOLD = 6
COOLDOWN_PERIOD = 60  # 1 minute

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


def get_mdns_hostname(ip):
    """Fallback: Query mDNS for .local names if standard DNS fails."""
    try:
        res = subprocess.run(
            ["avahi-resolve-host-by-addr", ip],
            capture_output=True,
            text=True,
            timeout=2,
        )
        if res.returncode == 0 and res.stdout:
            # Output format: "192.168.1.7   hostname.local"
            parts = res.stdout.strip().split()
            if len(parts) >= 2:
                return parts[1].removesuffix(".local")
    except Exception:
        pass
    return ""


def resolve_identity(mac, ip, vendor, known_entry=None):
    """Priority: Alias -> Cached Hostname -> DNS Hostname -> mDNS -> Vendor -> MAC"""
    aliases = load_json(ALIAS_FILE)
    known_entry = known_entry or {}

    category = "Unknown"
    allow_alerts = True
    alias_name = None

    # 1. Check custom alias
    if mac in aliases:
        if isinstance(aliases[mac], dict):
            alias_name = aliases[mac].get("name", mac)
            allow_alerts = aliases[mac].get("alert", True)
            category = aliases[mac].get("category", "Unknown")
        else:
            alias_name = aliases[mac]

    # Reuse previously resolved hostname
    hostname = known_entry.get("hostname", "")

    # 2. Check Router/DNS
    if not hostname:
        try:
            res = subprocess.run(
                ["getent", "hosts", ip], capture_output=True, text=True, timeout=2
            )
            if res.returncode == 0 and res.stdout:
                parts = res.stdout.strip().split()
                if len(parts) >= 2:
                    candidate = parts[1].replace(".fios-router.home", "")
                    if candidate != ip:
                        hostname = candidate
        except Exception:
            pass

    # 3. Check mDNS fallback
    if not hostname:
        hostname = get_mdns_hostname(ip)

    display_name = alias_name if alias_name else (hostname if hostname else f"{vendor} ({ip})")
    return hostname, display_name, allow_alerts, category


def scan_lan(known=None):
    known = known or {}
    cmd = [
        "sudo",
        "/usr/sbin/arp-scan",
        "--ouifile=/usr/share/arp-scan/ieee-oui.txt",
        "--localnet",
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"arp-scan failed: {result.stderr}")

    devices = {}
    for line in result.stdout.splitlines():
        match = re.match(
            r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-f:]+)\s+(.+)", line, re.IGNORECASE
        )
        if match:
            ip = match.group(1)
            mac = match.group(2).upper()
            vendor = match.group(3).strip()

            hostname, name, allow_alerts, category = resolve_identity(
                mac, ip, vendor, known.get(mac)
            )

            devices[mac] = {
                "ip": ip,
                "vendor": vendor,
                "hostname": hostname,
                "display_name": name,
                "allow_alerts": allow_alerts,
                "category": category,
            }

    return devices


print("Nosy LAN watcher v2.1 online.")

while True:
    try:
        known = load_json(KNOWN_FILE)
        previous = load_json(STATE_FILE)
        current = scan_lan(known)

        # 1. NEW DEVICES DISCOVERY
        for mac, info in current.items():
            if mac not in known:
                if info["allow_alerts"]:
                    msg = (
                        f"[LAN] NEW DEVICE DISCOVERED\n"
                        f"Name: {info['display_name']}\n"
                        f"IP: {info['ip']}\n"
                        f"Vendor: {info['vendor']}\n"
                        f"MAC: {mac}"
                    )
                    notify(msg)
                known[mac] = info

        state = {}

        # 2. PROCESS ACTIVE/ONLINE DEVICES
        for mac, info in current.items():
            old = previous.get(mac)
            was_offline = old is not None and old.get("online") is False

            # Only notify if alerts are allowed AND the device is not marked as silent IoT
            if was_offline:
                if info.get("allow_alerts") and info.get("category") != "IoT":
                    notify(
                        f"[LAN] DEVICE RECONNECTED\n"
                        f"Name: {info['display_name']}\n"
                        f"IP: {info['ip']}\n"
                        f"MAC: {mac}"
                    )

            state[mac] = {
                **info,
                "online": True,
                "misses": 0,  # Reset misses clean on active scan
            }

        # 3. PROCESS MISSING DEVICES
        for mac, old in previous.items():
            if mac in current:
                continue

            misses = old.get("misses", 0) + 1
            online = old.get("online", True)

            # Trigger offline transition ONLY ONCE when threshold is reached
            if online and misses >= OFFLINE_THRESHOLD:
                if old.get("allow_alerts", True) and old.get("category") != "IoT":
                    notify(
                        f"[LAN] DEVICE OFFLINE\n"
                        f"Name: {old.get('display_name', 'Unknown')}\n"
                        f"IP: {old.get('ip', 'Unknown')}\n"
                        f"MAC: {mac}"
                    )
                online = False

            state[mac] = {
                "ip": old.get("ip"),
                "vendor": old.get("vendor"),
                "hostname": old.get("hostname", ""),
                "display_name": old.get("display_name"),
                "allow_alerts": old.get("allow_alerts", True),
                "online": online,
                "misses": misses,
                "category": old.get("category", "Unknown")
            }

        save_json(STATE_FILE, state)
        save_json(KNOWN_FILE, known)

        online_count = len([x for x in state.values() if x.get("online")])
        print(f"Cycle complete. {online_count} online / {len(state)} total.")

    except Exception as e:
        message = f"LAN watcher error: {e}"
        notify(message)

    time.sleep(POLL_INTERVAL)
    
