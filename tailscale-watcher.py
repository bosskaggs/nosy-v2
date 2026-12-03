#!/usr/bin/env python3

import json
import os
import subprocess
import time

STATE_FILE = "/opt/nosyneighbour/ts/ts_state.json"
KNOWN_FILE = "/opt/nosyneighbour/ts/known_nodes.json"
NOTIFY_SCRIPT = "/opt/nosyneighbour/notify.sh"

POLL_INTERVAL = 60


def notify(message):
    print(f"\n--- TAILSCALE NOTIFICATION ---\n{message}\n--------------------")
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


def get_tailscale_status():
    try:
        res = subprocess.run(
            ["tailscale", "status", "--json"],
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(res.stdout)
    except Exception as e:
        print(f"Error executing tailscale status: {e}")
        return None


def scan_tailnet():
    status = get_tailscale_status()
    if not status or "Peer" not in status:
        return {}

    nodes = {}
    peers = status.get("Peer", {})

    for node_key, peer in peers.items():
        # Clean host name
        dns_name = peer.get("DNSName", "").split(".")[0]
        host_name = peer.get("HostName", dns_name)
        ip = peer.get("TailscaleIPs", [""])[0]
        is_online = peer.get("Online", False)
        os_type = peer.get("OS", "Unknown")

        nodes[node_key] = {
            "hostname": host_name,
            "ip": ip,
            "online": is_online,
            "os": os_type,
        }

    return nodes


print("Nosy Tailscale watcher online.")

while True:
    try:
        known = load_json(KNOWN_FILE)
        previous = load_json(STATE_FILE)
        current = scan_tailnet()

        if current:
            # 1. NEW TAILSCALE NODE DISCOVERED
            for node_id, info in current.items():
                if node_id not in known:
                    msg = (
                        f"[TS] NEW NODE DISCOVERED\n"
                        f"Host: {info['hostname']}\n"
                        f"IP: {info['ip']}\n"
                        f"OS: {info['os']}"
                    )
                    notify(msg)
                    known[node_id] = info

            # 2. ONLINE / OFFLINE TRANSITION TRACKING
            state = {}
            for node_id, info in current.items():
                old = previous.get(node_id, {})
                was_online = old.get("online", False)
                is_online = info["online"]

                # Node came back online
                if is_online and not was_online and node_id in previous:
                    notify(
                        f"[TS] NODE ONLINE\n"
                        f"Host: {info['hostname']}\n"
                        f"IP: {info['ip']}"
                    )

                # Node dropped offline
                elif not is_online and was_online:
                    notify(
                        f"[TS] NODE OFFLINE\n"
                        f"Host: {info['hostname']}\n"
                        f"IP: {info['ip']}"
                    )

                state[node_id] = info

            save_json(STATE_FILE, state)
            save_json(KNOWN_FILE, known)

            online_count = len([x for x in state.values() if x.get("online")])
            print(f"[TS] Sync complete. {online_count}/{len(state)} nodes online.")

    except Exception as e:
        message = f"Tailscale watcher error: {e}"
        notify(message)

    time.sleep(POLL_INTERVAL)
