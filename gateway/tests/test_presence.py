"""REST and MCP presence contracts; no physical action or network."""
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch, AsyncMock, Mock

from fastapi.testclient import TestClient
import gateway
import mcp_server
import httpx


class PresenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for name, value in {
            "DISABLED": Path(temp.name) / "disabled",
            "generation_lock": threading.Lock(),
            "last_submission": float("-inf"),
        }.items():
            p = patch.object(gateway, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.info = {"reachable": True, "state": "asleep", "clients": 12,
                     "ears": {"left": None, "right": None},
                     "hardware": {"audio_input": True, "rfid": False}}
        self.deps = dict.fromkeys(("kokoro", "ffmpeg", "ffprobe", "fluidsynth", "soundfont"), "ok")
        for name, value in (("verified_state", self.info), ("nabweb.read", self.info), ("dependency_status", self.deps)):
            p = patch("gateway." + name, return_value=value)
            p.start()
            self.addCleanup(p.stop)
        self.client = TestClient(gateway.app)
        self.addCleanup(self.client.close)
        self.headers = {"Authorization": f"Bearer {gateway.API_KEY}"}

    def test_health_asleep_is_healthy(self):
        response = self.client.get("/v1/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "components":
            dict.fromkeys(("gateway", "enki", "speech", "music"), "ok")})

    def test_health_degraded(self):
        self.info.update(reachable=False, state="unknown")
        self.deps["fluidsynth"] = "unavailable"
        data = self.client.get("/v1/health").json()
        self.assertEqual(data["status"], "degraded")
        self.assertEqual(data["components"]["enki"], "unavailable")
        self.assertEqual(data["components"]["music"], "unavailable")
        self.assertEqual(data["components"]["speech"], "ok")

    def test_unknown_health(self):
        self.info["state"] = "unknown"
        data = self.client.get("/v1/health").json()
        self.assertEqual(data["status"], "degraded")
        self.assertEqual(data["components"]["enki"], "unknown")

    def test_protected_endpoints(self):
        for path in ("/v1/state", "/v1/diagnostics"):
            self.assertEqual(self.client.get(path).status_code, 401)
            self.assertEqual(self.client.get(path, headers={"Authorization":"Bearer wrong"}).status_code, 401)

    def test_state_contract(self):
        self.assertEqual(self.client.get("/v1/state", headers=self.headers).json(),
                         {"state":"asleep","available":False,"commands_enabled":True})
        self.info["state"] = "idle"
        self.assertTrue(self.client.get("/v1/state", headers=self.headers).json()["available"])

    def test_busy_and_disabled(self):
        self.info["state"] = "idle"
        with gateway.generation_lock:
            self.assertFalse(gateway.state()["available"])
        with patch.object(gateway, "last_submission", time.monotonic() + 10):
            self.assertFalse(gateway.state()["available"])
        gateway.DISABLED.touch()
        self.assertEqual(gateway.state(), {"state":"idle","available":False,"commands_enabled":False})

    def test_diagnostics_contract(self):
        data = self.client.get("/v1/diagnostics", headers=self.headers).json()
        self.assertEqual(data["enki"]["nabd"], {"state":"asleep","clients":12})
        self.assertEqual(data["dependencies"], self.deps)
        self.assertEqual(set(data), {"version","enki","dependencies"})


class StateMCPTests(unittest.IsolatedAsyncioTestCase):
    async def test_state_read(self):
        with patch("mcp_server.httpx.AsyncClient") as factory:
            client = factory.return_value.__aenter__.return_value
            client.get = AsyncMock(return_value=httpx.Response(200, json={
                "state":"asleep","available":False,"commands_enabled":True}))
            self.assertEqual(await mcp_server.enki_get_state(),
                {"state":"asleep","available":False,"commands_enabled":True})
            self.assertEqual(client.get.call_args.args[0], mcp_server.GATEWAY + "/v1/state")

    async def test_unavailable_state(self):
        with patch("mcp_server.httpx.AsyncClient") as factory:
            client = factory.return_value.__aenter__.return_value
            client.get = AsyncMock(side_effect=httpx.ConnectError("unavailable"))
            self.assertEqual(await mcp_server.enki_get_state(),
                {"state":"unknown","available":False,"commands_enabled":None})


class VerifiedStateTests(unittest.TestCase):
    def setUp(self):
        # Tests of the historical backend must not depend on local .env.
        backend = patch.object(gateway, "native_state", None)
        backend.start()
        self.addCleanup(backend.stop)

    def test_native_agreement(self):
        native = Mock()
        native.read.return_value = {"reachable": True, "state": "idle"}
        with patch.object(gateway, "native_state", native), \
             patch("gateway.blockly_state") as legacy, \
             patch("gateway.nabweb.read", return_value={"reachable": True, "state": "idle"}) as read:
            self.assertEqual(gateway.verified_state(), {"reachable": True, "state": "idle"})
            legacy.assert_not_called()
            read.assert_called_once_with(fresh=True)

    def test_native_failure_no_fallback(self):
        native = Mock()
        native.read.return_value = {"reachable": False, "state": "unknown"}
        with patch.object(gateway, "native_state", native), \
             patch("gateway.blockly_state") as legacy, \
             patch("gateway.nabweb.read", return_value={"reachable": True, "state": "idle"}):
            self.assertEqual(gateway.verified_state(), {"reachable": False, "state": "unknown"})
            legacy.assert_not_called()

    def test_native_disagreement(self):
        native = Mock()
        native.read.return_value = {"reachable": True, "state": "asleep"}
        with patch.object(gateway, "native_state", native), \
             patch("gateway.blockly_state") as legacy, \
             patch("gateway.nabweb.read", return_value={"reachable": True, "state": "idle"}):
            self.assertEqual(gateway.verified_state(), {"reachable": True, "state": "unknown"})
            legacy.assert_not_called()

    def test_agreement_and_disagreement(self):
        for primary, secondary, expected in (
            ("idle", "idle", "idle"),
            ("asleep", "asleep", "asleep"),
            ("playing", "playing", "playing"),
            ("idle", "asleep", "unknown"),
            ("asleep", "idle", "unknown"),
            ("unknown", "idle", "unknown"),
        ):
            with self.subTest(primary=primary, secondary=secondary), \
                 patch("gateway.blockly_state", return_value={"reachable": True, "state": primary}), \
                 patch("gateway.nabweb.read", return_value={"reachable": True, "state": secondary}) as read:
                self.assertEqual(gateway.verified_state(), {"reachable": True, "state": expected})
                read.assert_called_once_with(fresh=True)

    def test_unreachable_source(self):
        for a, b in ((False, True), (True, False), (False, False)):
            with self.subTest(primary=a, secondary=b), \
                 patch("gateway.blockly_state", return_value={"reachable": a, "state": "idle"}), \
                 patch("gateway.nabweb.read", return_value={"reachable": b, "state": "idle"}):
                self.assertEqual(gateway.verified_state(), {"reachable": False, "state": "unknown"})

    def test_live_without_dependencies(self):
        with patch("gateway.blockly_state", side_effect=AssertionError("network")), \
             patch("gateway.nabweb.read", side_effect=AssertionError("network")), \
             patch("gateway.dependency_status", side_effect=AssertionError("dependencies")):
            client = TestClient(gateway.app)
            self.addCleanup(client.close)
            response = client.get("/v1/live")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"status": "ok"})
