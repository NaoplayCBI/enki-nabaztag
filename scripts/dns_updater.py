"""Update only the existing Enki A record. Read-only unless --apply."""
import argparse
import ipaddress
import subprocess
import sys
import time
import os
import re
import socket
from pathlib import Path
from dotenv import dotenv_values

import httpx

from deployment_config import dns_target


class AwayFromHome(ValueError):
    pass


def normalize_mac(value):
    parts = value.lower().split(":")
    if len(parts) != 6 or any(not re.fullmatch(r"[0-9a-f]{1,2}", p) for p in parts):
        raise AwayFromHome("Invalid home gateway MAC configuration")
    return ":".join(p.zfill(2) for p in parts)


def command(*args):
    return subprocess.check_output(args, text=True, timeout=5,
                                   stderr=subprocess.DEVNULL)


def route_to(destination):
    output = command("/sbin/route", "-n", "get", destination)
    fields = dict(re.findall(r"^\s*(gateway|interface):\s*(\S+)", output, re.M))
    return fields["gateway"], fields["interface"]


def require_home(expected, *, dns_routes=False):
    if not expected:
        raise AwayFromHome("Home gateway MAC not configured")
    expected = normalize_mac(expected)
    try:
        gateway, interface = route_to("default")
        ipaddress.IPv4Address(gateway)
        if not re.fullmatch(r"en\d+", interface):
            raise AwayFromHome("Default route is not a physical network interface")
        # Only DNS operations depend on these external services. Public HTTPS
        # without DNS management still requires the physical route and router MAC.
        for hostname in (("api.ipify.org", "api.gandi.net") if dns_routes else ()):
            addresses = {entry[4][0] for entry in socket.getaddrinfo(
                hostname, 443, socket.AF_INET, socket.SOCK_STREAM)}
            if not addresses or any(route_to(ip) != (gateway, interface) for ip in addresses):
                raise AwayFromHome("Unexpected route to external service")
        output = command("/usr/sbin/arp", "-n", gateway)
        match = re.search(r"\bat\s+([0-9a-fA-F:]+)\s+on\s+(\S+)", output)
        if not match or match[2] != interface or normalize_mac(match[1]) != expected:
            raise AwayFromHome("Home gateway not recognized")
    except (OSError, subprocess.SubprocessError, KeyError, ValueError) as exc:
        if isinstance(exc, AwayFromHome):
            raise
        raise AwayFromHome("Cannot verify home network") from None


def public_ip(client):
    response = client.get("https://api.ipify.org")
    response.raise_for_status()
    ip = ipaddress.IPv4Address(response.text.strip())
    if not ip.is_global or ip.is_multicast:
        raise ValueError("Not a public unicast IPv4 address")
    return str(ip)


def credential():
    result = subprocess.run(
        ["security", "find-generic-password", "-a", "enki",
         "-s", "Enki-Gandi-LiveDNS", "-w"],
        capture_output=True, text=True, timeout=60, check=True,
    )
    token = result.stdout.strip()
    if not token:
        raise ValueError("Missing Gandi token")
    return token


def check(apply, home_mac, target):
    require_home(home_mac, dns_routes=True)
    with httpx.Client(timeout=15, trust_env=False, follow_redirects=False) as client:
        ip = public_ip(client)
        headers = {"Authorization": "Bearer " + credential()}
        response = client.get(target.url, headers=headers)
        response.raise_for_status()
        record = response.json()
        values = record["rrset_values"]
        if record["rrset_name"] != target.record or record["rrset_type"] != "A" or len(values) != 1:
            raise ValueError("Unexpected record; refusing modification")
        ipaddress.IPv4Address(values[0])
        if values == [ip]:
            print("DNS already matches public IPv4.", flush=True)
            return
        if not apply:
            print("DNS differs; read-only check, no change.", flush=True)
            return
        require_home(home_mac, dns_routes=True)
        if public_ip(client) != ip:
            raise AwayFromHome("Public IP changed during check; update skipped")
        require_home(home_mac, dns_routes=True)
        response = client.put(target.url, headers=headers,
                              json={"rrset_values": [ip], "rrset_ttl": record["rrset_ttl"]})
        response.raise_for_status()
        response = client.get(target.url, headers=headers)
        response.raise_for_status()
        if response.json()["rrset_values"] != [ip]:
            raise ValueError("DNS update verification failed")
        print("Enki A record updated and verified.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    config = {**dotenv_values(Path(__file__).resolve().parents[1] / 'gateway' / '.env'), **os.environ}
    home_mac = config.get('ENKI_HOME_GATEWAY_MAC')
    try:
        target = dns_target(config)
    except ValueError as exc:
        parser.error(str(exc))
    if not home_mac:
        parser.error('Missing ENKI_HOME_GATEWAY_MAC')
    while True:
        try:
            check(args.apply, home_mac, target)
        except AwayFromHome as exc:
            print(f'DNS skipped: {exc}', flush=True)
            if not args.watch:
                return 1
        except httpx.HTTPStatusError as exc:
            print(f"DNS check failed: HTTP {exc.response.status_code}", file=sys.stderr)
            if not args.watch:
                return 1
        except (httpx.HTTPError, subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError):
            print("DNS check failed: network, credential or record error.", file=sys.stderr)
            if not args.watch:
                return 1
        if not args.watch:
            return 0
        time.sleep(300)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
