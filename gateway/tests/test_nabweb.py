import unittest
from unittest.mock import patch
from nabweb import NabWeb, parse_system_info
import httpx

# Minimal synthetic fixture reflecting the observed NabWeb structure.
HTML = """<h5 class="card-title">Processus Nabd</h5>
<dl><dt>État</dt><dd>asleep</dd>
<dt>Clients (y compris le site Web)</dt><dd>12</dd></dl>
<h5 class="card-title">Matériel</h5>
<dl><dt>Ordinateur</dt><dd>Raspberry Pi\x00</dd>
<dt>Oreille gauche</dt><dd>ok (position=10)</dd>
<dt>Oreille droite</dt><dd>ok (position=10)</dd>
<dt>Entrée son</dt><dd>Oui</dd>
<dt>RFID ou NFC</dt><dd>Non</dd></dl>"""


class NabWebTests(unittest.TestCase):
    def test_observed_layout(self):
        result = parse_system_info(HTML)
        self.assertEqual(result["state"], "asleep")
        self.assertEqual(result["clients"], 12)
        self.assertEqual(result["ears"]["left"], {"status":"ok","position":10})
        self.assertEqual(result["ears"]["right"], {"status":"ok","position":10})
        self.assertEqual(result["hardware"], {"audio_input":True,"rfid":False})

    def test_idle(self):
        self.assertEqual(parse_system_info(HTML.replace("asleep", "idle"))["state"], "idle")

    def test_unknown(self):
        self.assertEqual(parse_system_info(HTML.replace("asleep", "unexpected"))["state"], "unknown")
        self.assertEqual(parse_system_info("<p>asleep</p>")["state"], "unknown")

    def test_duplicate_state(self):
        self.assertEqual(parse_system_info(HTML.replace("<dd>asleep</dd>", "<dd>asleep</dd><dt>État</dt><dd>idle</dd>"))["state"], "unknown")

    def test_english(self):
        self.assertEqual(parse_system_info('<h5 class="card-title">Nabd process</h5><dl><dt>State</dt><dd>playing</dd></dl>')["state"], "playing")

    def test_cache_and_copy(self):
        adapter = NabWeb("http://192.168.10.10:8080")
        with patch("nabweb.httpx.stream") as stream:
            response = stream.return_value.__enter__.return_value
            response.headers = {"content-type": "text/html"}
            response.iter_bytes.return_value = iter([HTML.encode()])
            first = adapter.read()
            first["state"] = "idle"
            self.assertEqual(adapter.read()["state"], "asleep")
            self.assertEqual(stream.call_count, 1)

    def test_unreachable(self):
        adapter = NabWeb("http://192.168.10.10:8080")
        with patch("nabweb.httpx.stream", side_effect=httpx.ConnectError("unavailable")):
            result = adapter.read()
            self.assertFalse(result["reachable"])
            self.assertEqual(result["state"], "unknown")

    def test_reject_public_address(self):
        with self.assertRaises(ValueError):
            NabWeb("http://8.8.8.8:8080")
