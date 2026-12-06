"""Run all hardware-independent suites from a clean temporary source copy."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
SUITES = (
    ("Gateway / MCP", "gateway"),
    ("Native Adapter", "native"),
    ("Deployment configuration / DNS", "scripts"),
)
NATIVE_FLAGS = ("STATE", "LEDS", "EARS", "ANIMATION", "AUDIO",
                "VERIFIED_AUDIO", "VERIFIED_EXPRESSION")


def copy_python_files(source, destination):
    """Copy only regular Python files, never local configuration or keys."""
    if source.is_symlink() or not source.is_dir():
        raise ValueError(f"Expected a real source directory: {source}")
    destination.mkdir(parents=True, exist_ok=True)
    for path in sorted(source.glob("*.py")):
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected a regular Python file: {path}")
        shutil.copyfile(path, destination / path.name)


def test_environment(root):
    home = root / "home"
    temporary = root / "tmp"
    home.mkdir(mode=0o700)
    temporary.mkdir(mode=0o700)
    # Do not pass through the caller's Enki settings, credentials, proxy
    # variables, Python overrides or SSH agent environment.
    return {
        "PATH": os.environ.get("PATH", os.defpath),
        "HOME": str(home),
        "TMPDIR": str(temporary),
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "KOKORO_URL": "http://127.0.0.1:8880",
        "ENKI_URL": "http://192.0.2.1:8080",
        "AUDIO_URL": "http://192.0.2.2:8765",
        **{"ENKI_NATIVE_" + flag: "off" for flag in NATIVE_FLAGS},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="enki-tests-") as directory:
        root = Path(directory)
        for _, module in SUITES:
            source = ROOT / module
            destination = root / module
            copy_python_files(source, destination)
            copy_python_files(source / "tests", destination / "tests")
        # This key is synthetic, is never used against a running Gateway,
        # and exists only within the private temporary directory.
        key = root / "gateway" / ".api-key"
        with key.open("x", encoding="utf-8") as file:
            file.write("offline-test-only\n")
        key.chmod(0o600)
        environment = test_environment(root)
        failed = []
        for name, module in SUITES:
            print(f"\n=== {name} ===", flush=True)
            command = [sys.executable, "-m", "unittest", "discover", "-s", "tests"]
            if args.verbose:
                command.append("-v")
            result = subprocess.run(command, cwd=root / module, env=environment)
            if result.returncode:
                failed.append(name)
        if failed:
            print("\nFailed suites: " + ", ".join(failed), file=sys.stderr)
            return 1
        print("\nAll three test suites passed.", flush=True)
        return 0


if __name__ == "__main__":
    sys.exit(main())
