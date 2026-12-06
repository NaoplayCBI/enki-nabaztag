"""Validate portable deployment settings before starting services."""
import re
from dataclasses import dataclass

LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")
CLIENT_ID = re.compile(r"[A-Za-z0-9._-]{1,128}\Z")


def dns_name(value, setting, *, fqdn=True):
    """Accept only ASCII DNS labels, without URLs, ports or wildcards."""
    if not isinstance(value, str) or not value or not value.isascii() or len(value) > 253:
        raise ValueError(f"Invalid {setting}")
    name = value.lower()
    labels = name.split(".")
    if (any(not LABEL.fullmatch(label) for label in labels)
            or (fqdn and (len(labels) < 2 or labels[-1].isdigit()))):
        raise ValueError(f"Invalid {setting}")
    return name


@dataclass(frozen=True)
class PublicSettings:
    host: str
    client: str

    @property
    def oauth(self):
        origin = "https://" + self.host
        return {
            "ENKI_OAUTH_ISSUER": origin + "/realms/enki",
            "ENKI_MCP_RESOURCE": origin + "/mcp",
            "ENKI_OAUTH_AUDIENCE": origin + "/mcp",
            "ENKI_OAUTH_CLIENT": self.client,
        }


def public_settings(config):
    host = dns_name(config.get("ENKI_PUBLIC_HOST"), "ENKI_PUBLIC_HOST")
    client = config.get("ENKI_OAUTH_CLIENT")
    if not isinstance(client, str) or not CLIENT_ID.fullmatch(client):
        raise ValueError("Invalid ENKI_OAUTH_CLIENT")
    settings = PublicSettings(host, client)
    for key, expected in settings.oauth.items():
        if config.get(key) != expected:
            raise ValueError(f"Public OAuth configuration mismatch: {key}")
    return settings


@dataclass(frozen=True)
class DnsTarget:
    zone: str
    record: str

    @property
    def host(self):
        return self.record + "." + self.zone

    @property
    def url(self):
        return ("https://api.gandi.net/v5/livedns/domains/"
                + self.zone + "/records/" + self.record + "/A")


def dns_target(config):
    """Target one existing non-apex A record; never take an arbitrary API URL."""
    zone = dns_name(config.get("ENKI_DNS_ZONE"), "ENKI_DNS_ZONE")
    record = dns_name(config.get("ENKI_DNS_RECORD"), "ENKI_DNS_RECORD", fqdn=False)
    target = DnsTarget(zone, record)
    dns_name(target.host, "DNS target hostname")
    if config.get("ENKI_PUBLIC_HOST"):
        host = dns_name(config["ENKI_PUBLIC_HOST"], "ENKI_PUBLIC_HOST")
        if host != target.host:
            raise ValueError("DNS target must match ENKI_PUBLIC_HOST")
    return target
