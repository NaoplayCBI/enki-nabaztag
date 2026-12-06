"""Exercise real Kokoro synthesis in an independent local checkout.

Run with Kokoro-FastAPI/.venv/bin/python from this Enki source tree.
Does not start a listener, call the Gateway or contact the Nabaztag.
Download reference weights separately before running.
"""
import hashlib
import io
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
KOKORO = ROOT / "Kokoro-FastAPI"
REVISION = "b59f648ba180460f7768c523d277d3c3c9c5a3a9"
MODEL_FILES = {
    "api/src/models/v1_0/kokoro-v1_0.pth":
        "496dba118d1a58f5f3db2efc88dbdc216e0483fc89fe6e47ee1f2c53f18ad1e4",
    "api/src/models/v1_0/config.json":
        "5abb01e2403b072bf03d04fde160443e209d7a0dad49a423be15196b9b43c17f",
}
VOICE_FILE = "api/src/voices/v1_0/ff_siwis.pt"
VOICE_BLOB = "5910d6a296f1e4713b426b18b3625ac4481bd952"


def check_source():
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise RuntimeError("Reference smoke test requires macOS arm64")
    if sys.version_info[:3] != (3, 12, 16):
        raise RuntimeError("Reference smoke test requires Python 3.12.16")
    if KOKORO.is_symlink() or not KOKORO.is_dir():
        raise RuntimeError("Expected an independent Kokoro-FastAPI checkout")
    if Path(sys.prefix).resolve() != (KOKORO / ".venv").resolve():
        raise RuntimeError("Use the Kokoro interpreter in this checkout")
    revision = subprocess.check_output(
        ["git", "-C", str(KOKORO), "rev-parse", "HEAD"], text=True).strip()
    if revision != REVISION:
        raise RuntimeError("Kokoro source revision differs from reference")
    changes = subprocess.check_output(
        ["git", "-C", str(KOKORO), "status", "--porcelain",
         "--untracked-files=no"], text=True)
    if changes.strip():
        raise RuntimeError("Kokoro tracked source files have been modified")
    if (KOKORO / ".env").exists() or (KOKORO / ".env").is_symlink():
        raise RuntimeError("Refusing to load an existing Kokoro .env")


def check_assets():
    for relative, expected in MODEL_FILES.items():
        path = KOKORO / relative
        with path.open("rb") as file:
            actual = hashlib.file_digest(file, "sha256").hexdigest()
        if actual != expected:
            raise RuntimeError(f"SHA-256 mismatch: {relative}")
        print(f"Verified SHA-256: {relative}", flush=True)
    voice = subprocess.check_output(
        ["git", "-C", str(KOKORO), "hash-object", "--no-filters", VOICE_FILE],
        text=True).strip()
    if voice != VOICE_BLOB:
        raise RuntimeError("Reference voice Git blob mismatch")
    print("Verified reference voice: ff_siwis", flush=True)


def main():
    check_source()
    check_assets()
    os.chdir(KOKORO)
    sys.path.insert(0, str(KOKORO))
    sys.path.insert(0, str(KOKORO / "api"))
    with tempfile.TemporaryDirectory(prefix="enki-kokoro-smoke-") as directory:
        os.environ.update({
            "USE_GPU": "true",
            "DEVICE_TYPE": "mps",
            "PYTORCH_ENABLE_MPS_FALLBACK": "1",
            "MODEL_DIR": str(KOKORO / "api/src/models"),
            "VOICES_DIR": str(KOKORO / "api/src/voices/v1_0"),
            "DEFAULT_VOICE": "ff_siwis",
            "ENABLE_WEB_PLAYER": "false",
            "ENABLE_INNO_TUNER": "false",
            "ENABLE_DEBUG_ENDPOINTS": "false",
            "ALLOW_DEV_UNLOAD": "false",
            "ALLOW_LOCAL_VOICE_SAVING": "false",
            "API_KEYS": "[]",
            "TEMP_FILE_DIR": directory,
            "HF_HUB_OFFLINE": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "API_LOG_LEVEL": "INFO",
        })
        import numpy as np
        import soundfile
        import torch
        from fastapi.testclient import TestClient
        from api.src.main import app

        if not torch.backends.mps.is_available():
            raise RuntimeError("Apple MPS is unavailable")
        # TestClient runs the real ASGI lifespan without opening a network port.
        with TestClient(app) as client:
            response = client.post("/v1/audio/speech", json={
                "model": "kokoro",
                "input": "Bonjour. Ceci est un test de synthèse vocale en français.",
                "voice": "ff_siwis",
                "response_format": "mp3",
                "speed": 1.0,
            })
            if response.status_code != 200:
                raise RuntimeError(
                    f"Kokoro returned HTTP {response.status_code}")
            if response.headers.get("content-type", "").split(";")[0] != "audio/mpeg":
                raise RuntimeError("Unexpected response media type")
            samples, rate = soundfile.read(io.BytesIO(response.content))
            if rate <= 0 or samples.size == 0:
                raise RuntimeError("Empty audio")
            duration = len(samples) / rate
            if (not 0.5 < duration < 60 or
                    not np.isfinite(samples).all() or
                    float(np.max(np.abs(samples))) <= 0.0001):
                raise RuntimeError("Invalid or silent audio")
            print(f"Kokoro HTTP 200: {len(response.content)} bytes, "
                  f"{duration:.2f} seconds, {rate} Hz, non-silent MP3.",
                  flush=True)
    print("Real Kokoro synthesis passed; no physical command submitted.",
          flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
