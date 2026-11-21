#!/usr/bin/env python3

import subprocess
import json
import time
import os

NOTIFY_SCRIPT = "/opt/nosyneighbour/notify.sh"
STATE_FILE = "/opt/nosyneighbour/tailscale_state.json"
ERROR_FILE = "/opt/nosyneighbour/last_error.txt"

POLL_INTERVAL = 30


def run(cmd):
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed: {' '.join(cmd)}\n{result.stderr}"
        )

    return result.stdout


def load_state():
    if not os.path.exists(STATE_FILE):
        return {}

    with open(STATE_FILE, "r") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return {}


def save_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)


def notify(message):
    subprocess.run([NOTIFY_SCRIPT, message])


def load_last_error():

    if not os.path.exists(ERROR_FILE):
        return ""

    try:
        with open(ERROR_FILE, "r") as f:
            return f.read().strip()
    except Exception:
        return ""


def save_last_error(message):

    with open(ERROR_FILE, "w") as f:
        f.write(message)


def clear_last_error():

    if os.path.exists(ERROR_FILE):
        os.remove(ERROR_FILE)


def notify_error_once(message):

    last_error = load_last_error()

    if last_error != message:
        notify(message)
        save_last_error(message)


def tailscaled_running():

    result = subprocess.run(
        ["systemctl", "is-active", "tailscaled"],
        capture_output=True,
        text=True
    )

    return result.stdout.strip() == "active"


def get_tailscale_status():

    if not tailscaled_running():
        raise RuntimeError(
            "tailscaled service is not running"
        )

    out = run(["tailscale", "status", "--json"])

    data = json.loads(out)

    backend = data.get("BackendState", "Unknown")

    #
    # Normal startup states.
    # Do not alert on these.
    #
    if backend in ["NoState", "Starting"]:
        return {}

    #
    # Real issues worth alerting on.
    #
    if backend not in ["Running"]:
        raise RuntimeError(
            f"Tailscale requires attention. State={backend}"
        )

    nodes = {}

    peers = data.get("Peer") or {}

    for peer in peers.values():

        name = (
            peer.get("HostName")
            or peer.get("DNSName")
            or peer.get(
                "TailscaleIPs",
                ["unknown"]
            )[0]
        )

        online = bool(peer.get("Online", False))

        nodes[name] = {
            "online": online,
            "ips": peer.get("TailscaleIPs", [])
        }

    self_node = data.get("Self") or {}

    self_name = (
        self_node.get("HostName")
        or self_node.get("DNSName")
        or "self"
    )

    nodes[self_name] = {
        "online": True,
        "ips": self_node.get(
            "TailscaleIPs",
            []
        )
    }

    return nodes


def main():

    state = load_state()

    notify(
        "NosyNeighbour online and monitoring tailnet."
    )

    while True:

        try:

            current = get_tailscale_status()

            #
            # During startup Tailscale may briefly
            # return NoState or Starting.
            #
            if not current:
                time.sleep(POLL_INTERVAL)
                continue

            clear_last_error()

        except Exception as e:

            notify_error_once(
                f"Tailscale watcher error: {e}"
            )

            time.sleep(POLL_INTERVAL)
            continue

        for name, info in current.items():

            was = state.get(name, {}).get("online")
            now = info["online"]

            #
            # Do not spam discoveries after reboot.
            #
            if was is None:
                continue

            elif was is False and now is True:

                notify(
                    f"[TS] Node ONLINE: "
                    f"{name} "
                    f"({', '.join(info['ips'])})"
                )

            elif was is True and now is False:

                notify(
                    f"[TS] Node OFFLINE: {name}"
                )

        for name in list(state.keys()):

            if name not in current:

                notify(
                    f"[TS] Lost visibility of node: {name}"
                )

                state.pop(name, None)

        new_state = {}

        for name, info in current.items():

            new_state[name] = {
                "online": info["online"],
                "ips": info["ips"]
            }

        state = new_state

        save_state(state)

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
    
