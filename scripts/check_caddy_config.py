"""Check the adapted public Caddy configuration without starting a server."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
HOST = "enki.example.net"
BIND = "192.168.10.10"
MCP = frozenset(("/mcp", "/.well-known/oauth-protected-resource/mcp"))
IDENTITY = frozenset((
    "/realms/enki/.well-known/openid-configuration",
    "/realms/enki/protocol/openid-connect/auth",
    "/realms/enki/protocol/openid-connect/token",
    "/realms/enki/protocol/openid-connect/certs",
    "/realms/enki/protocol/openid-connect/revoke",
    "/realms/enki/login-actions/*",
    "/resources/*",
))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(config):
    require(config.get("admin", {}).get("disabled") is True,
            "Caddy admin API is not disabled")
    servers = config["apps"]["http"]["servers"]
    require(len(servers) == 1, "Unexpected number of HTTP servers")
    server = next(iter(servers.values()))
    require(server.get("listen") == [BIND + ":8443"],
            "Unexpected listener")
    require(set(server.get("protocols", [])) == {"h1", "h2"},
            "Unexpected HTTP protocols")
    require(server.get("automatic_https", {}).get("disable_redirects") is True,
            "Automatic redirects are not disabled")
    proxies = {}
    fallback = []
    removed_server = []
    hosts = []

    def walk(routes, scope=None):
        for route in routes:
            match = route.get("match", [])
            current = scope
            if match:
                require(len(match) == 1, "Unexpected alternative matcher")
                matcher = match[0]
                if set(matcher) == {"host"}:
                    require(matcher["host"] == [HOST],
                            "Unexpected virtual host")
                    hosts.extend(matcher["host"])
                elif set(matcher) == {"path"}:
                    require(scope is None, "Unexpected nested path matcher")
                    current = frozenset(matcher["path"])
                    require(current in (MCP, IDENTITY), "Unexpected path allowlist")
                else:
                    raise ValueError("Unexpected route matcher")
            for handler in route.get("handle", []):
                name = handler["handler"]
                if name == "subroute":
                    walk(handler["routes"], current)
                elif name == "headers":
                    response = handler.get("response", {})
                    removed_server.extend(h.lower() for h in response.get("delete", []))
                elif name == "reverse_proxy":
                    require(current in (MCP, IDENTITY),
                            "Reverse proxy outside expected path scope")
                    require(current not in proxies, "Duplicate reverse proxy")
                    proxies[current] = handler
                elif name == "static_response":
                    require(current is None and not match,
                            "Unexpected scoped static response")
                    require(str(handler.get("status_code")) == "404",
                            "Default response must be 404")
                    fallback.append(handler)
                else:
                    raise ValueError(f"Unexpected handler: {name}")

    walk(server["routes"])
    require(hosts == [HOST], "Missing or duplicate hostname matcher")
    require(set(proxies) == {MCP, IDENTITY}, "Missing expected proxy")
    require(len(fallback) == 1, "Missing or duplicate default 404")
    require("server" in removed_server, "Server header removal missing")
    for scope, address in ((MCP, "127.0.0.1:8001"),
                           (IDENTITY, "127.0.0.1:8081")):
        handler = proxies[scope]
        require(handler.get("upstreams") == [{"dial": address}],
                "Unexpected proxy upstream")
        request = handler.get("headers", {}).get("request", {})
        headers = {key.lower(): value for key, value in request.get("set", {}).items()}
        if scope == MCP:
            require(headers.get("host") == ["127.0.0.1:8001"],
                    "Unexpected MCP upstream Host")
        else:
            expected = {"host": [HOST], "x-forwarded-host": [HOST],
                        "x-forwarded-port": ["443"], "x-forwarded-proto": ["https"]}
            require(all(headers.get(k) == v for k, v in expected.items()),
                    "Incorrect identity upstream forwarded headers")
            deleted = {key.lower() for key in request.get("delete", [])}
            require({"forwarded", "x-forwarded-prefix"} <= deleted,
                    "Untrusted forwarding headers not removed")
    print("Public configuration: listener, protocols and hostname verified.")
    print("MCP: 2 allowed paths, loopback upstream verified.")
    print("Identity: 7 allowed path patterns, forwarded headers verified.")
    print("Admin API disabled; Server header removed; default 404 present.")
    print("Static adapted configuration check passed; no server started.")


def main():
    environment = {**os.environ, "ENKI_PUBLIC_HOST": HOST, "ENKI_CADDY_BIND": BIND}
    result = subprocess.run(
        ["caddy", "adapt", "--config", str(ROOT / "proxy/Caddyfile.public"),
         "--adapter", "caddyfile"],
        env=environment, check=True, stdout=subprocess.PIPE, text=True,
        timeout=30)
    verify(json.loads(result.stdout))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(f"Caddy configuration check failed: {exc}", file=sys.stderr)
        sys.exit(1)
