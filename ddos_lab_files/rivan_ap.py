#!/usr/bin/env python3
"""
Rivan DDoS lab - set up a Cisco Aironet 2700 (autonomous) over the console cable.

Default run only READS the AP (show commands) and saves the output to a file.
  --apply  pushes the lab config into running memory (lost on reboot)
  --save   also runs 'write memory' (only add this if you want it permanent)

Install once:  pip install pyserial
Close SecureCRT first (it holds the COM port).

Examples:
  python rivan_ap.py --port COM3 --m 1              # inspect only
  python rivan_ap.py --port COM3 --m 1 --apply      # configure, not saved
  python rivan_ap.py --port COM3 --m 1 --apply --save
"""
import argparse
import getpass
import sys
import time

try:
    import serial  # pyserial
except ImportError:
    sys.exit("pyserial is missing: run  pip install pyserial")


def read_all(ser, wait=1.0):
    time.sleep(wait)
    out = b""
    while True:
        n = ser.in_waiting
        if not n:
            time.sleep(0.3)
            if not ser.in_waiting:
                break
            continue
        out += ser.read(n)
    return out.decode(errors="replace")


def send(ser, line, wait=1.0):
    ser.write((line + "\r").encode())
    return read_all(ser, wait)


def login(ser):
    """Get to the privileged (#) prompt. Passwords are typed by you, never stored."""
    out = send(ser, "", 1.5)
    for _ in range(8):
        tail = out.rstrip()
        if "Username:" in tail[-40:]:
            out = send(ser, input("AP username: "), 1.5)
        elif tail.endswith("Password:"):
            out = send(ser, getpass.getpass("AP password: "), 2)
        elif tail.endswith("#"):
            return tail.splitlines()[-1]
        elif tail.endswith(">"):
            out = send(ser, "enable", 1.5)
        elif "[yes/no]" in tail:  # setup dialog on a blank unit
            out = send(ser, "no", 3)
        else:
            out = send(ser, "", 1.5)
    sys.exit("Could not reach the # prompt. Last output:\n" + out)


def lab_config(m, psk):
    net = f"10.{m}.1"
    return [
        "configure terminal",
        "interface BVI1",
        f" ip address {net}.200 255.255.255.0",
        "exit",
        f"ip default-gateway {net}.4",
        f"ip dhcp excluded-address {net}.1 {net}.99",
        f"ip dhcp excluded-address {net}.150 {net}.254",
        "ip dhcp pool PHONES",
        f" network {net}.0 255.255.255.0",
        f" default-router {net}.200",
        " dns-server 8.8.8.8",
        "exit",
        f"dot11 ssid Rivan-Lab-{m}",
        " authentication open",
        " authentication key-management wpa version 2",
        f" wpa-psk ascii 0 {psk}",
        " guest-mode",
        "exit",
        "interface Dot11Radio0",
        " encryption mode ciphers aes-ccm",
        f" ssid Rivan-Lab-{m}",
        " no shutdown",
        "exit",
        "interface Dot11Radio1",
        " encryption mode ciphers aes-ccm",
        f" ssid Rivan-Lab-{m}",
        " no shutdown",
        "exit",
        "end",
    ]


INSPECT = [
    "show version | include image|Model|uptime",
    "show ip interface brief",
    "show running-config | section dot11 ssid",
    "show running-config | section interface Dot11Radio",
    "show running-config | include ip dhcp|default-gateway",
    "show dot11 associations",
]


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", required=True, help="COM port, e.g. COM3 (Device Manager > Ports)")
    p.add_argument("--m", type=int, required=True, help="monitor number, e.g. 1")
    p.add_argument("--apply", action="store_true", help="push the lab config (running only)")
    p.add_argument("--save", action="store_true", help="also 'write memory'")
    a = p.parse_args()

    with serial.Serial(a.port, 9600, timeout=1) as ser:
        prompt = login(ser)
        send(ser, "terminal length 0")

        # Safety: make sure this is the AP, not the switch.
        ver = send(ser, "show version", 3)
        if "AIR-" not in ver and "Aironet" not in ver:
            sys.exit(f"Prompt '{prompt}' is not an Aironet AP. "
                     "Move the console cable to the AP's CONSOLE port.")

        log = [f"=== {prompt} ==="]
        for cmd in INSPECT:
            log.append(f"\n### {cmd}\n" + send(ser, cmd, 2))
        fname = f"ap-{a.m}-before.txt"
        with open(fname, "w", encoding="utf-8") as f:
            f.write("\n".join(log))
        print("\n".join(log))
        print(f"\nSaved current state to {fname}")

        if not a.apply:
            print("\nInspect only. Re-run with --apply to configure.")
            return

        psk = getpass.getpass(f"Wi-Fi password for Rivan-Lab-{a.m} (8+ chars): ")
        if len(psk) < 8:
            sys.exit("Wi-Fi password must be at least 8 characters.")

        errors = []
        for line in lab_config(a.m, psk):
            out = send(ser, line, 0.8)
            if "% " in out:
                errors.append(f"{line.strip()}\n{out.strip()}")
        if errors:
            print("\nSome lines were rejected:\n\n" + "\n\n".join(errors))

        print("\n" + send(ser, "show ip interface brief", 2))

        if a.save:
            print(send(ser, "write memory", 5))
            print("Saved to startup-config.")
        else:
            print("Applied to running config only (a reboot restores the old config).")

        print(f"\nTest from the VM:  ping -c 3 10.{a.m}.1.200")


if __name__ == "__main__":
    main()
