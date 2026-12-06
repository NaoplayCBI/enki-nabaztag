"""Restricted SSH transport for native state and bounded physical operations."""
import json
import subprocess
import threading
import uuid
import re
from pathlib import Path
from ipaddress import IPv4Address

STATES = frozenset(("idle", "playing", "asleep", "interactive", "recording"))
TIMEOUT = 8
MAX_RESPONSE = 4096


class NativeState:
    def __init__(self, host, key, known_hosts):
        address = IPv4Address(host)
        if not address.is_private or address.is_loopback or address.is_unspecified:
            raise ValueError("Native adapter requires a private LAN IPv4 address")
        self.host = str(address)
        self.key = Path(key).expanduser().resolve()
        self.known_hosts = Path(known_hosts).expanduser().resolve()
        if not self.key.is_file() or not self.known_hosts.is_file():
            raise ValueError("Native adapter SSH identity or known_hosts missing")
        self.lock = threading.Lock()

    def read(self):
        unavailable = {"reachable": False, "state": "unknown"}
        if not self.lock.acquire(timeout=TIMEOUT):
            return unavailable
        try:
            result = self._invoke(b'{"operation":"state"}\n', TIMEOUT)
            if len(result.stdout) > MAX_RESPONSE:
                return unavailable
            data = json.loads(result.stdout)
            if (not isinstance(data, dict) or set(data) != {"status", "state"}
                    or data["status"] != "ok" or not isinstance(data["state"], str)
                    or data["state"] not in STATES):
                return unavailable
            return {"reachable": True, "state": data["state"]}
        except (OSError, ValueError, subprocess.SubprocessError):
            return unavailable
        finally:
            self.lock.release()

    def _invoke(self, payload, timeout):
        return subprocess.run(
                ["/usr/bin/ssh", "-F", "/dev/null", "-T",
                 "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
                 "-o", "IdentityAgent=none", "-o", "StrictHostKeyChecking=yes",
                 "-o", "GlobalKnownHostsFile=/dev/null",
                 "-o", "UserKnownHostsFile=" + str(self.known_hosts),
                 "-o", "ConnectTimeout=3", "-o", "ClearAllForwardings=yes",
                 "-i", str(self.key), "enki-adapter@" + self.host],
                input=payload, capture_output=True,
                timeout=timeout, check=True,
            )

    def leds(self, colors, duration):
        return self._command({"operation": "leds", "colors": colors, "duration": duration}, duration)

    def ears(self, left, right, duration):
        return self._command({"operation": "ears", "left": left, "right": right, "duration": duration}, duration + 3)

    def animate(self, events, duration, nominal_duration):
        return self._command({"operation": "animate", "animation": events, "duration": duration}, nominal_duration)

    def audio(self, token, duration):
        return self._command({"operation": "audio", "token": token, "duration": duration}, duration + 10)

    def verified_audio(self, token, duration, size, digest):
        return self._command({"operation": "verified_audio", "token": token,
                              "duration": duration, "size": size, "sha256": digest}, duration + 45)

    def verified_expression(self, token, duration, size, digest, events, active_duration):
        return self._command({"operation": "verified_expression", "token": token,
                              "duration": duration, "size": size, "sha256": digest,
                              "animation": events, "animation_duration": active_duration}, duration + 45)

    def _command(self, request, duration):
        # If the SSH outcome is lost we cannot know whether nabd acted.
        unknown = {"status": "unknown", "message_id": "enki-" + str(uuid.uuid4()),
                   "detail": "Native outcome unavailable. Do not retry automatically."}
        if not self.lock.acquire(timeout=TIMEOUT):
            return {"status": "rejected", "message_id": unknown["message_id"],
                    "detail": "Native transport busy; no command sent."}
        try:
            payload = json.dumps(request).encode() + b"\n"
            result = self._invoke(payload, duration + 25)
            if len(result.stdout) > MAX_RESPONSE:
                return unknown
            data = json.loads(result.stdout)
            if not isinstance(data, dict):
                return unknown
            status = data.get("status")
            request_id = data.get("request_id")
            if status == "rejected" and data.get("error") in ("invalid_request", "audio_origin_unavailable", "busy", "not_idle", "audio_spool_busy", "audio_preparation_failed") and request_id is None:
                return {"status": "rejected", "message_id": unknown["message_id"],
                        "detail": "Native adapter rejected the request."}
            if (not isinstance(request_id, str)
                    or not re.fullmatch(r"enki-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", request_id)
                    or not isinstance(status, str)
                    or status not in {"completed", "canceled", "expired", "failed", "unknown", "rejected"}):
                return unknown
            response = {"status": status, "message_id": request_id}
            if status == "completed":
                if request["operation"] in ("verified_audio", "verified_expression"):
                    if data.get("audio_verified") is not True:
                        return unknown
                    response["detail"] = "Audio integrity verified on Enki and native processing completed; not independent physical confirmation."
                else:
                    response["detail"] = "Native processing completed; not independent physical confirmation."
            elif status == "unknown":
                response["detail"] = "Native outcome uncertain. Do not retry automatically."
            elif status == "rejected":
                response["detail"] = "Native adapter refused execution."
            return response
        except (OSError, ValueError, subprocess.SubprocessError):
            return unknown
        finally:
            self.lock.release()
