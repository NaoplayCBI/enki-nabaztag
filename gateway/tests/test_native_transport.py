"""Native SSH transport tests; no network or physical device."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

from native_transport import NativeState, TIMEOUT, MAX_RESPONSE


class NativeTransportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.key = Path(temp.name) / "key"
        self.hosts = Path(temp.name) / "known_hosts"
        self.key.touch()
        self.hosts.touch()
        self.reader = NativeState("192.168.10.10", self.key, self.hosts)

    def test_secure_invocation(self):
        with patch("native_transport.subprocess.run", return_value=Mock(stdout=b'{"status":"ok","state":"idle"}')) as run:
            self.assertEqual(self.reader.read(), {"reachable": True, "state": "idle"})
            args, kwargs = run.call_args
            command = args[0]
            self.assertEqual(command[0], "/usr/bin/ssh")
            self.assertEqual(command[-1], "enki-adapter@192.168.10.10")
            for option in ("BatchMode=yes", "IdentitiesOnly=yes", "IdentityAgent=none",
                           "StrictHostKeyChecking=yes", "GlobalKnownHostsFile=/dev/null",
                           "UserKnownHostsFile=" + str(self.hosts.resolve()), "ClearAllForwardings=yes"):
                self.assertIn(option, command)
            self.assertEqual(kwargs["input"], b'{"operation":"state"}\n')
            self.assertEqual(kwargs["timeout"], TIMEOUT)
            self.assertTrue(kwargs["check"])
            self.assertNotIn("shell", kwargs)

    def test_invalid_responses(self):
        for raw in (b"", b"bad", b"[]", b'{"status":"ok","state":"unknown"}',
                    b'{"status":"ok","state":[]}', b'{"status":"ok","state":"idle","extra":1}',
                    b'{"status":"unavailable","state":"unknown"}', b"x" * (MAX_RESPONSE + 1)):
            with self.subTest(raw=raw), patch("native_transport.subprocess.run", return_value=Mock(stdout=raw)):
                self.assertEqual(self.reader.read(), {"reachable": False, "state": "unknown"})

    def test_transport_failures_release_lock(self):
        for error in (OSError(), subprocess.TimeoutExpired("ssh", TIMEOUT),
                      subprocess.CalledProcessError(255, "ssh")):
            with self.subTest(error=type(error)), patch("native_transport.subprocess.run", side_effect=error):
                self.assertEqual(self.reader.read(), {"reachable": False, "state": "unknown"})
                self.assertFalse(self.reader.lock.locked())

    def test_busy_transport(self):
        self.reader.lock = Mock()
        self.reader.lock.acquire.return_value = False
        with patch("native_transport.subprocess.run") as run:
            self.assertEqual(self.reader.read(), {"reachable": False, "state": "unknown"})
            run.assert_not_called()
            self.reader.lock.release.assert_not_called()

    def test_invalid_configuration(self):
        for host in ("8.8.8.8", "127.0.0.1", "0.0.0.0", "invalid"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                NativeState(host, self.key, self.hosts)
        with self.assertRaises(ValueError):
            NativeState("192.168.10.10", self.key.parent / "missing", self.hosts)


if __name__ == "__main__":
    unittest.main()
