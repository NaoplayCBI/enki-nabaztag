import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from private_spool import create_spool, close_spool, purge_orphans, MARKER, ORPHAN_GRACE


class PrivateSpoolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.future = time.time() + ORPHAN_GRACE + 10

    def spool(self, locked=False):
        with patch("private_spool.tempfile.tempdir", str(self.root)):
            path, fd = create_spool()
        (path / "audio.mp3").write_bytes(b"test")
        if locked:
            self.addCleanup(os.close, fd)
        else:
            os.close(fd)
        return path

    def purge(self, now=None, active=None):
        purge_orphans(self.root, active, now=self.future if now is None else now)

    def test_expired_orphan_removed(self):
        path = self.spool()
        self.purge()
        self.assertFalse(path.exists())

    def test_recent_orphan_retained_then_removed(self):
        path = self.spool()
        self.purge(now=time.time())
        self.assertTrue(path.exists())
        self.purge()
        self.assertFalse(path.exists())

    def test_live_lock_protects_other_instance(self):
        path = self.spool(locked=True)
        self.purge()
        self.assertTrue(path.exists())

    def test_explicit_active_path_protected(self):
        path = self.spool()
        self.purge(active=path)
        self.assertTrue(path.exists())

    def test_symlinks_not_followed(self):
        path = self.spool()
        target = self.root / "outside"
        target.mkdir()
        (target / "secret").write_text("keep")
        (path / "link").symlink_to(target, target_is_directory=True)
        (self.root / "enki-private-abcdefgh").symlink_to(target, target_is_directory=True)
        self.purge()
        self.assertTrue(path.exists())
        self.assertTrue((target / "secret").exists())

    def test_legacy_and_wrong_permissions_ignored(self):
        legacy = self.root / "enki-private-abcdefgh"
        legacy.mkdir(mode=0o700)
        path = self.spool()
        path.chmod(0o755)
        self.purge()
        self.assertTrue(legacy.exists())
        self.assertTrue(path.exists())

    def test_recent_nested_content_protects_tree(self):
        path = self.spool()
        nested = path / "expression-test"
        nested.mkdir(mode=0o700)
        audio = nested / "music.mp3"
        audio.write_bytes(b"test")
        os.utime(audio, (self.future, self.future))
        self.purge()
        self.assertTrue(path.exists())

    def test_removal_error_is_nonfatal(self):
        path = self.spool()
        with patch("private_spool.shutil.rmtree", side_effect=PermissionError), self.assertLogs("private_spool", level="WARNING"):
            self.purge()
        self.assertTrue(path.exists())

    def test_normal_shutdown(self):
        with patch("private_spool.tempfile.tempdir", str(self.root)):
            path, fd = create_spool()
        close_spool(path, fd)
        self.assertFalse(path.exists())
