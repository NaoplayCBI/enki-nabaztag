"""Foreground supervisor with optional local OAuth stack and private control socket."""
import os
import argparse
import fcntl
import json
import stat
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen
from dotenv import dotenv_values
from dns_updater import require_home
from deployment_config import public_settings, dns_target
from ipaddress import IPv4Address

ROOT = Path(__file__).resolve().parents[1]
GATEWAY = ROOT / "gateway"
sys.path.insert(0, str(GATEWAY))
from auth_config import allowed_subjects
children = []
stopping = False
control = None
phase = "starting"
RUNTIME = ROOT / ".runtime"
SOCKET = RUNTIME / "control.sock"


def control_command(command):
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
            conn.settimeout(3)
            conn.connect(str(SOCKET))
            conn.sendall(command.encode("ascii") + b"\n")
            with conn.makefile("rb") as stream:
                result = json.loads(stream.readline())
    except (OSError, ValueError):
        print("No responsive Enki supervisor. Check manually started services with lsof.")
        return 1
    print(result["phase"])
    for child in result.get("services", []):
        print(f"{child['name']}: PID {child['pid']} — {child['state']}")
    return 0


def handle_control():
    global stopping
    if control is None:
        return
    try:
        conn, _ = control.accept()
    except BlockingIOError:
        return
    with conn:
        conn.settimeout(0.2)
        try:
            command = conn.recv(64).strip()
            if command == b"stop":
                stopping = True
            elif command != b"status":
                return
            response = {"phase": "stopping" if stopping else phase,
                        "services": [{"name": name, "pid": p.pid,
                                      "state": "running" if p.poll() is None else "exited"}
                                     for name, p in children]}
            conn.sendall((json.dumps(response) + "\n").encode())
        except OSError:
            pass


def stop(signum, frame):
    global stopping
    stopping = True


def check_running():
    handle_control()
    if stopping:
        raise InterruptedError()
    for name, process in children:
        if process.poll() is not None:
            raise RuntimeError(f"{name} exited with status {process.returncode}")


def check_port(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((host, port))
        except OSError as exc:
            raise RuntimeError(f"Cannot bind {host}:{port}: {exc}") from exc


def kokoro_env():
    env = dict(os.environ)
    active = env.get("VIRTUAL_ENV")
    excluded = {str(GATEWAY / ".venv" / "bin")}
    if active:
        excluded.add(str(Path(active) / "bin"))
    env["PATH"] = os.pathsep.join(
        p for p in env.get("PATH", "").split(os.pathsep)
        if p and p not in excluded
    )
    for name in ("VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT", "UV_PYTHON",
                 "UV_WORKING_DIR", "UV_PROJECT", "PYTHONHOME", "PYTHONPATH",
                 "CONDA_PREFIX", "CONDA_DEFAULT_ENV"):
        env.pop(name, None)
    env.update(HOST="127.0.0.1", API_LOG_LEVEL="WARNING",
               HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
               UV_PROJECT_ENVIRONMENT=str(ROOT / "Kokoro-FastAPI" / ".venv"))
    return env


def launch(name, command, cwd, env=None):
    process = subprocess.Popen(command, cwd=cwd, env=env, start_new_session=True)
    children.append((name, process))
    print(f"Starting {name} (PID {process.pid})", flush=True)


def ready(url, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        check_running()
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"Readiness timeout: {url}")


def postgres_ready(pg_bin, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        check_running()
        result = subprocess.run(
            [str(pg_bin / "pg_isready"), "-h", "127.0.0.1", "-p", "5432", "-t", "1"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
        if result.returncode == 0:
            return
        time.sleep(0.5)
    raise RuntimeError("PostgreSQL readiness timeout")


def keycloak_env(java):
    # Retrieve only when needed; never put the password in command arguments.
    try:
        result = subprocess.run(
            ["/usr/bin/security", "find-generic-password", "-a", "keycloak",
             "-s", "Enki-Keycloak-PostgreSQL", "-w"],
            capture_output=True, text=True, timeout=60, check=True)
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError("Keycloak database secret unavailable in Keychain") from None
    password = result.stdout.rstrip("\n")
    if not password:
        raise RuntimeError("Empty Keycloak database secret")
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("KC_", "KCRAW_"))}
    env.update(JAVA_HOME=str(java),
               PATH=str(java / "bin") + ":" + os.environ.get("PATH", ""),
               KC_DB="postgres",
               KC_DB_URL="jdbc:postgresql://127.0.0.1:5432/keycloak",
               KC_DB_USERNAME="keycloak",
               KCRAW_DB_PASSWORD=password)
    return env


def cleanup():
    # Stop database only after dependent services have stopped.
    database = [(n, p) for n, p in children if n == "PostgreSQL"]
    services = [(n, p) for n, p in children if n != "PostgreSQL"]
    for _name, process in reversed(services):
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    deadline = time.monotonic() + 10
    for _name, process in reversed(services):
        try:
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            pass
    for _name, process in reversed(services):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
    for _name, process in database:
        if process.poll() is None:
            # SIGINT requests PostgreSQL fast shutdown (clean rollback/checkpoint).
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=60)
            except subprocess.TimeoutExpired:
                print("PostgreSQL shutdown still in progress; inspect manually.", file=sys.stderr)
                return
    print("Enki services stopped.", flush=True)


def main():
    global control, phase
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "status", "stop"], nargs="?", default="start")
    parser.add_argument("--oauth", action="store_true", help="Start local Keycloak and authenticated MCP too")
    parser.add_argument("--dns", action="store_true", help="Watch DNS in read-only mode")
    parser.add_argument("--dns-apply", action="store_true", help="Watch DNS and allow guarded updates")
    parser.add_argument("--public", action="store_true", help="Explicitly start public HTTPS with OAuth; DNS monitoring is optional")
    args = parser.parse_args()
    if args.public:
        args.oauth = True
    if args.dns and args.dns_apply:
        parser.error("Choose --dns or --dns-apply, not both")
    if args.action != "start":
        return control_command(args.action)
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    lock = None
    owns_lock = False
    try:
        RUNTIME.mkdir(mode=0o700, exist_ok=True)
        st = RUNTIME.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
            raise RuntimeError("Runtime directory must be private and owned by current user")
        lock = open(RUNTIME / "supervisor.lock", "a")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Enki supervisor is already running") from None
        owns_lock = True
        SOCKET.unlink(missing_ok=True)
        control = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        control.bind(str(SOCKET))
        SOCKET.chmod(0o600)
        control.listen(4)
        control.setblocking(False)
        config = {**dotenv_values(GATEWAY / ".env"), **os.environ}
        watch_dns = args.dns or args.dns_apply
        home_mac = config.get("ENKI_HOME_GATEWAY_MAC")
        public = public_settings(config) if args.public else None
        target = dns_target(config) if watch_dns else None
        if watch_dns and not home_mac:
            raise RuntimeError("Missing ENKI_HOME_GATEWAY_MAC in local configuration")
        if args.public:
            require_home(home_mac, dns_routes=watch_dns)
            bind = str(IPv4Address(config.get("ENKI_CADDY_BIND") or ""))
            address = IPv4Address(bind)
            if not address.is_private or address.is_loopback or address.is_unspecified or address.is_link_local:
                raise RuntimeError("Caddy must bind to the reserved home LAN IPv4")
            if bind != urlsplit(config["AUDIO_URL"]).hostname:
                raise RuntimeError("Caddy bind must match the configured Mac LAN address")
            caddy = Path(config.get("ENKI_CADDY_BIN") or "/opt/homebrew/opt/caddy/bin/caddy").expanduser()
            if not caddy.is_file():
                raise RuntimeError("Caddy installation missing")
            check_port(bind, 8443)
        if not (GATEWAY / ".api-key").is_file():
            raise RuntimeError("Missing gateway/.api-key")
        audio = urlsplit(config["AUDIO_URL"])
        check_port("127.0.0.1", 8880)
        check_port("127.0.0.1", 8000)
        check_port(audio.hostname, audio.port)
        if args.oauth:
            subjects = allowed_subjects(config.get("ENKI_ALLOWED_SUB") or "",
                                        config.get("ENKI_ALLOWED_SUBS") or "")
            keycloak = Path(config.get("ENKI_KEYCLOAK_HOME") or "~/Keycloak/keycloak-26.8.2").expanduser()
            java = Path(config.get("ENKI_JAVA_HOME") or "/opt/homebrew/opt/openjdk@25/libexec/openjdk.jdk/Contents/Home").expanduser()
            if not (keycloak / "bin/kc.sh").is_file() or not (java / "bin/java").is_file():
                raise RuntimeError("Keycloak or Java installation missing; check local configuration")
            pg_bin = Path(config.get("ENKI_POSTGRES_BIN") or "/opt/homebrew/opt/postgresql@17/bin").expanduser()
            pg_data = Path(config.get("ENKI_POSTGRES_DATA") or "/opt/homebrew/var/postgresql@17").expanduser()
            if not (pg_bin / "postgres").is_file() or not (pg_bin / "pg_isready").is_file() or not (pg_data / "PG_VERSION").is_file():
                raise RuntimeError("PostgreSQL installation or data directory missing")
            if (pg_data / "PG_VERSION").read_text().strip() != "17":
                raise RuntimeError("Expected PostgreSQL 17 data directory")
            check_port("127.0.0.1", 5432)
            check_port("127.0.0.1", 8081)
            check_port("127.0.0.1", 8001)
        check_running()
        launch("Kokoro", ["bash", "./start-gpu_mac.sh"],
               ROOT / "Kokoro-FastAPI",
               kokoro_env())
        ready("http://127.0.0.1:8880/openapi.json", 180)
        check_running()
        launch("Gateway", [sys.executable, "-m", "uvicorn", "gateway:app",
                            "--host", "127.0.0.1", "--port", "8000"], GATEWAY)
        ready("http://127.0.0.1:8000/v1/live", 30)
        if args.oauth:
            check_running()
            launch("PostgreSQL", [str(pg_bin / "postgres"), "-D", str(pg_data),
                   "-h", "127.0.0.1", "-p", "5432"], pg_data)
            postgres_ready(pg_bin)
            check_running()
            launch("Keycloak (production, local)", ["bash", "bin/kc.sh", "start",
                   "--http-enabled=true", "--http-host=127.0.0.1", "--http-port=8081",
                   "--hostname=http://127.0.0.1:8081", "--cache=local",
                   "--proxy-headers=xforwarded", "--proxy-trusted-addresses=127.0.0.1"], keycloak,
                   keycloak_env(java))
            ready("http://127.0.0.1:8081/realms/enki/.well-known/openid-configuration", 180)
            check_running()
            launch("MCP HTTP", [sys.executable, "mcp_server.py", "--transport", "streamable-http"],
                   GATEWAY, {**os.environ, **(public.oauth if public else {}),
                             "ENKI_ALLOWED_SUB": "",
                             "ENKI_ALLOWED_SUBS": ",".join(sorted(subjects))})
            ready("http://127.0.0.1:8001/.well-known/oauth-protected-resource/mcp", 30)
        if watch_dns:
            command = [sys.executable, str(ROOT / "scripts" / "dns_updater.py"), "--watch"]
            if args.dns_apply:
                command.append("--apply")
            launch("DNS Updater (write enabled)" if args.dns_apply else "DNS Updater (read-only)",
                   command, GATEWAY, {**os.environ, "ENKI_HOME_GATEWAY_MAC": home_mac,
                                      "ENKI_DNS_ZONE": target.zone, "ENKI_DNS_RECORD": target.record,
                                      "ENKI_PUBLIC_HOST": public.host if public else config.get("ENKI_PUBLIC_HOST") or ""})
        if args.public:
            require_home(home_mac, dns_routes=watch_dns)
            launch("Caddy (public HTTPS)", [str(caddy), "run", "--config",
                   str(ROOT / "proxy" / "Caddyfile.public"), "--adapter", "caddyfile"],
                   ROOT, {**os.environ, "ENKI_CADDY_BIND": bind, "ENKI_PUBLIC_HOST": public.host})
            print("Public HTTPS starting; certificate and external reachability not yet verified.", flush=True)
        next_home_check = time.monotonic() + 10
        phase = "ready"
        print("Enki ready: http://127.0.0.1:8000/docs — Ctrl+C to stop.", flush=True)
        while True:
            check_running()
            if args.public and time.monotonic() >= next_home_check:
                require_home(home_mac, dns_routes=watch_dns)
                check_port_address = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                try:
                    check_port_address.bind((bind, 0))
                finally:
                    check_port_address.close()
                next_home_check = time.monotonic() + 10
            time.sleep(0.5)
    except InterruptedError:
        return 0
    except (OSError, RuntimeError, KeyError, ValueError, TypeError) as exc:
        print(f"Startup failed: {exc}", file=sys.stderr)
        return 1
    finally:
        try:
            if children:
                cleanup()
        finally:
            if control is not None:
                control.close()
            if owns_lock:
                SOCKET.unlink(missing_ok=True)
            if lock is not None:
                lock.close()


if __name__ == "__main__":
    sys.exit(main())
