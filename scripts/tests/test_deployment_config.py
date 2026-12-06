"""Offline deployment configuration and DNS safeguard tests."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import deployment_config as config
import dns_updater as dns

HOST = "rabbit.example.net"
ZONE = "example.net"
RECORD = "rabbit"
MAC = "02:00:00:00:00:01"
PUBLIC = {
    "ENKI_PUBLIC_HOST": HOST,
    "ENKI_OAUTH_CLIENT": "enki-test",
    "ENKI_OAUTH_ISSUER": f"https://{HOST}/realms/enki",
    "ENKI_MCP_RESOURCE": f"https://{HOST}/mcp",
    "ENKI_OAUTH_AUDIENCE": f"https://{HOST}/mcp",
}
DNS = {"ENKI_DNS_ZONE": ZONE, "ENKI_DNS_RECORD": RECORD}


class DeploymentConfigTests(unittest.TestCase):
    def test_public_settings_without_dns(self):
        settings = config.public_settings(PUBLIC)
        self.assertEqual(settings.host, HOST)
        self.assertEqual(settings.oauth, {k: v for k, v in PUBLIC.items()
                                         if k != "ENKI_PUBLIC_HOST"})

    def test_reject_unsafe_hostnames(self):
        for value in (None, "", "localhost", "127.0.0.1", "https://example.net",
                      "example.net:443", "example.net/path", "*.example.net",
                      "example.net.", "a..example.net", "-a.example.net",
                      "a_.example.net", "a.example.net\n", "é.example.net",
                      "a" * 64 + ".example.net", "a.example.net {"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                config.public_settings({**PUBLIC, "ENKI_PUBLIC_HOST": value})

    def test_reject_oauth_mismatch(self):
        for name in ("ENKI_OAUTH_ISSUER", "ENKI_OAUTH_AUDIENCE", "ENKI_MCP_RESOURCE"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                config.public_settings({**PUBLIC, name: "https://other.example.net/mcp"})
        for value in ("", "a b", None):
            with self.subTest(client=value), self.assertRaises(ValueError):
                config.public_settings({**PUBLIC, "ENKI_OAUTH_CLIENT": value})

    def test_dns_target_matches_public_host(self):
        target = config.dns_target({**PUBLIC, **DNS})
        self.assertEqual(target.host, HOST)
        self.assertEqual(target.url, "https://api.gandi.net/v5/livedns/domains/example.net/records/rabbit/A")
        self.assertEqual(config.dns_target(DNS), target)

    def test_reject_unexpected_dns_target(self):
        for settings in ({**DNS, "ENKI_PUBLIC_HOST": "other.example.net"},
                         {**DNS, "ENKI_DNS_ZONE": "example.net/other"},
                         {**DNS, "ENKI_DNS_RECORD": "../other"},
                         {**DNS, "ENKI_DNS_RECORD": "@"},
                         {**DNS, "ENKI_DNS_RECORD": ""},
                         {"ENKI_DNS_RECORD": RECORD}):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                config.dns_target(settings)


class NetworkGuardTests(unittest.TestCase):
    @patch.object(dns.socket, "getaddrinfo", side_effect=AssertionError("unexpected external lookup"))
    @patch.object(dns, "command", return_value=f"router at {MAC} on en0")
    @patch.object(dns, "route_to", return_value=("192.168.10.1", "en0"))
    def test_public_without_dns_does_not_contact_dns_services(self, route, command, lookup):
        dns.require_home(MAC)
        route.assert_called_once_with("default")
        lookup.assert_not_called()

    @patch.object(dns.socket, "getaddrinfo")
    @patch.object(dns, "command", return_value="router at 02:00:00:00:00:02 on en0")
    @patch.object(dns, "route_to", return_value=("192.168.10.1", "en0"))
    def test_wrong_router_rejected(self, route, command, lookup):
        with self.assertRaises(dns.AwayFromHome):
            dns.require_home(MAC)
        lookup.assert_not_called()

    @patch.object(dns.socket, "getaddrinfo", return_value=[(None, None, None, None, ("192.0.2.1", 443))])
    @patch.object(dns, "command", return_value=f"router at {MAC} on en0")
    @patch.object(dns, "route_to", side_effect=[("192.168.10.1", "en0"), ("192.168.10.1", "utun0")])
    def test_dns_rejects_unexpected_routes(self, route, command, lookup):
        with self.assertRaises(dns.AwayFromHome):
            dns.require_home(MAC, dns_routes=True)


class DnsUpdateTests(unittest.TestCase):
    def run_check(self, apply, record, addresses=("198.51.100.10", "198.51.100.10"), guard_error=None):
        target = config.dns_target(DNS)
        client = Mock()
        response = Mock()
        response.json.return_value = record
        verified = Mock()
        verified.json.return_value = {**record, "rrset_values": [addresses[0]]}
        client.get.side_effect = [response, verified]
        context = Mock()
        context.__enter__ = Mock(return_value=client)
        context.__exit__ = Mock(return_value=False)
        with patch.object(dns.httpx, "Client", return_value=context), \
                patch.object(dns, "credential", return_value="synthetic-test-token"), \
                patch.object(dns, "public_ip", side_effect=addresses), \
                patch.object(dns, "require_home", side_effect=guard_error) as guard:
            try:
                dns.check(apply, MAC, target)
            except (ValueError, KeyError) as exc:
                return client, guard, exc
        return client, guard, None

    def record(self, **overrides):
        return {"rrset_name": RECORD, "rrset_type": "A",
                "rrset_values": ["198.51.100.20"], "rrset_ttl": 600, **overrides}

    def test_read_only_never_writes(self):
        client, guard, error = self.run_check(False, self.record())
        self.assertIsNone(error)
        client.put.assert_not_called()
        guard.assert_called_once_with(MAC, dns_routes=True)

    def test_write_only_exact_record_and_preserves_ttl(self):
        client, guard, error = self.run_check(True, self.record())
        self.assertIsNone(error)
        self.assertEqual(guard.call_count, 3)
        client.put.assert_called_once_with(config.dns_target(DNS).url,
            headers={"Authorization": "Bearer synthetic-test-token"},
            json={"rrset_values": ["198.51.100.10"], "rrset_ttl": 600})

    def test_reject_wrong_record_or_type_or_multiple_addresses(self):
        for record in (self.record(rrset_name="other"), self.record(rrset_type="AAAA"),
                       self.record(rrset_values=["198.51.100.20", "198.51.100.30"])):
            with self.subTest(record=record):
                client, guard, error = self.run_check(True, record)
                self.assertIsInstance(error, ValueError)
                client.put.assert_not_called()

    def test_ip_change_prevents_write(self):
        client, guard, error = self.run_check(True, self.record(),
                                             ("198.51.100.10", "198.51.100.11"))
        self.assertIsInstance(error, dns.AwayFromHome)
        client.put.assert_not_called()

    def test_network_change_prevents_write(self):
        client, guard, error = self.run_check(True, self.record(),
            guard_error=[None, None, dns.AwayFromHome("network changed")])
        self.assertIsInstance(error, dns.AwayFromHome)
        client.put.assert_not_called()


if __name__ == "__main__":
    unittest.main()
