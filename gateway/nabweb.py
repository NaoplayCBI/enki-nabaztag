"""Read-only NabWeb diagnostics adapter. No native commands or HTML execution."""
from html.parser import HTMLParser
import re
import threading
import time
from urllib.parse import urlsplit
from ipaddress import ip_address
import httpx

STATES = frozenset({"idle", "playing", "asleep", "interactive", "recording"})
MAX_BODY = 256 * 1024
CACHE_SECONDS = 5


class _Cards(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cards = []
        self.card = None
        self.tag = None
        self.parts = []
        self.label = None

    def handle_starttag(self, tag, attrs):
        if tag == "h5" and "card-title" in dict(attrs).get("class", "").split():
            self.card = {"title": "", "fields": []}
            self.cards.append(self.card)
            self.label = None
            self.tag = tag
            self.parts = []
        elif tag in ("dt", "dd") and self.card is not None:
            self.tag = tag
            self.parts = []

    def handle_data(self, data):
        if self.tag:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag != self.tag:
            return
        value = " ".join("".join(self.parts).split())
        if tag == "h5":
            self.card["title"] = value
        elif tag == "dt":
            self.label = value
        elif self.label is not None:
            self.card["fields"].append((self.label, value))
            self.label = None
        self.tag = None
        self.parts = []


def parse_system_info(html):
    """Extract allowlisted fields; absent or ambiguous values remain unknown."""
    parser = _Cards()
    parser.feed(html.replace("\x00", ""))
    parser.close()
    result = {"state": "unknown", "clients": None, "ears": {"left": None, "right": None},
              "hardware": {"audio_input": None, "rfid": None}}
    cards = [c for c in parser.cards if c["title"].casefold() in
             {"processus nabd", "nabd process"}]
    if len(cards) == 1:
        fields = cards[0]["fields"]
        states = [v for k, v in fields if k.casefold() in {"état", "state"}]
        if len(states) == 1 and states[0] in STATES:
            result["state"] = states[0]
        clients = [v for k, v in fields if k.casefold() in
                   {"clients (y compris le site web)", "clients (including web site)", "clients (including website)"}]
        if len(clients) == 1 and re.fullmatch(r"[0-9]{1,6}", clients[0]):
            result["clients"] = int(clients[0])
    cards = [c for c in parser.cards if c["title"].casefold() in {"matériel", "hardware"}]
    if len(cards) == 1:
        fields = cards[0]["fields"]
        for side, labels in (("left", {"oreille gauche", "left ear"}), ("right", {"oreille droite", "right ear"})):
            values = [v for k, v in fields if k.casefold() in labels]
            if len(values) == 1:
                match = re.fullmatch(r"(ok)\s*\(position=([0-9]{1,3})\)", values[0], re.I)
                if match:
                    result["ears"][side] = {"status": "ok", "position": int(match[2])}
        for name, labels in (("audio_input", {"entrée son", "sound input", "audio input"}), ("rfid", {"rfid ou nfc", "rfid or nfc"})):
            values = [v.casefold() for k, v in fields if k.casefold() in labels]
            if len(values) == 1:
                result["hardware"][name] = {"oui": True, "yes": True, "non": False, "no": False}.get(values[0])
    return result


class NabWeb:
    def __init__(self, enki_url):
        host = urlsplit(enki_url).hostname
        address = ip_address(host)
        if not address.is_private or address.is_loopback or address.is_unspecified:
            raise ValueError("NabWeb must be on the private LAN")
        literal = f"[{address}]" if address.version == 6 else str(address)
        self.url = f"http://{literal}/system-info/"
        self._lock = threading.Lock()
        self._value = None
        self._until = 0

    def read(self, *, fresh=False):
        import copy
        with self._lock:
            if not fresh and time.monotonic() < self._until:
                return copy.deepcopy(self._value)
            result = {"reachable": False, **parse_system_info("")}
            try:
                with httpx.stream("GET", self.url, timeout=httpx.Timeout(3, connect=1),
                                  trust_env=False, follow_redirects=False) as response:
                    response.raise_for_status()
                    result["reachable"] = True
                    if "text/html" in response.headers.get("content-type", "").lower():
                        body = bytearray()
                        deadline = time.monotonic() + 3
                        for chunk in response.iter_bytes(chunk_size=4096):
                            body.extend(chunk)
                            if len(body) > MAX_BODY or time.monotonic() > deadline:
                                raise ValueError("NabWeb response exceeds budget")
                        result.update(parse_system_info(body.decode("utf-8", errors="replace")))
            except (httpx.HTTPError, ValueError):
                pass
            self._value = result
            self._until = time.monotonic() + CACHE_SECONDS
            return copy.deepcopy(result)
