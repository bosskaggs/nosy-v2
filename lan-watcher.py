#!/usr/bin/env python3

import subprocess
import json
import re
import os
import time

STATE_FILE = "/opt/nosyneighbour/lan/lan_state.json"
KNOWN_FILE = "/opt/nosyneighbour/lan/known_devices.json"
NOTIFY_SCRIPT = "/opt/nosyneighbour/notify.sh"

POLL_INTERVAL = 300


def load_state():

    if not os.path.exists(STATE_FILE):
        return {}

    with open(STATE_FILE, "r") as f:

        try:
            return json.load(f)
        except:
            return {}


def save_state(state):

    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def load_known():

    if not os.path.exists(KNOWN_FILE):
        return {}

    with open(KNOWN_FILE, "r") as f:

        try:
            return json.load(f)
        except:
            return {}


def save_known(state):

    with open(KNOWN_FILE, "w") as f:
        json.dump(state, f, indent=2)


def get_hostname(ip):

    try:

        result = subprocess.run(
            ["getent", "hosts", ip],
            capture_output=True,
            text=True
        )

        if result.returncode != 0:
            return ""

        parts = result.stdout.strip().split()

        if len(parts) < 2:
            return ""

        hostname = parts[1]

        hostname = hostname.replace(
            ".fios-router.home",
            ""
        )

        return hostname

    except Exception:
        return ""


def scan_lan():

    cmd = [
        "/usr/sbin/arp-scan",
        "--ouifile=/usr/share/arp-scan/ieee-oui.txt",
        "--localnet"
    ]

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True
    )

    devices = {}

    for line in result.stdout.splitlines():

        match = re.match(
            r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-f:]+)\s+(.+)",
            line,
            re.IGNORECASE
        )

        if match:

            ip = match.group(1)
            mac = match.group(2).upper()
            vendor = match.group(3).strip()

            hostname = get_hostname(ip)

            devices[mac] = {
                "ip": ip,
                "vendor": vendor,
                "hostname": hostname
            }

    return devices


print("Nosy LAN watcher online.")

while True:

    try:

        known = load_known()
        current = scan_lan()

        for mac, info in current.items():

            if mac not in known:

                message = (
                    f"[LAN] NEW DEVICE\n"
                    f"IP: {info['ip']}\n"
                    f"Vendor: {info['vendor']}\n"
                    f"Host: {info['hostname'] or 'Unknown'}\n"
                    f"MAC: {mac}"
                )

                print(message)

                subprocess.run(
                    [
                        NOTIFY_SCRIPT,
                        message
                    ]
                )

                known[mac] = info

        save_state(current)
        save_known(known)

        print(f"Saved {len(current)} devices.")

    except Exception as e:

        message = f"LAN watcher error: {e}"
        
        print(message)
        
        subprocess.run([
            NOTIFY_SCRIPT,
            message
        ])

    time.sleep(POLL_INTERVAL)
