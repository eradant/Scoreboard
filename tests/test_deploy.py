"""tools/deploy.sh, run against temporary folders that stand in for the board."""

import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(*parts), "rb") as f:
        return f.read()


def write(path, text):
    with open(path, "w") as f:
        f.write(text)


@unittest.skipUnless(shutil.which("rsync"), "needs rsync")
class DeployTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = temporary.name
        self.board = os.path.join(self.folder, "board")
        self.scratch = os.path.join(self.folder, "scratch")
        os.mkdir(self.board)
        os.mkdir(self.scratch)
        write(os.path.join(self.board, "boot_out.txt"), "CircuitPython")
        write(os.path.join(self.board, "settings.toml"), "board's own")
        write(os.path.join(self.board, "old.py"), "left alone")

    def deploy(self, *args, path=None):
        env = dict(os.environ, CIRCUITPY=self.board, TMPDIR=self.scratch)
        if path:
            env["PATH"] = path + os.pathsep + env["PATH"]
        return subprocess.run(
            [os.path.join(ROOT, "tools", "deploy.sh")] + list(args),
            env=env, capture_output=True, text=True)

    def assert_tidy(self):
        """No staging folder is left, and nothing of the board's is changed."""
        self.assertEqual(os.listdir(self.scratch), [])
        self.assertEqual(read(self.board, "settings.toml"), b"board's own")
        self.assertEqual(read(self.board, "old.py"), b"left alone")

    def test_copies_the_board_files_writing_them_in_place(self):
        app = os.path.join(self.board, "app.py")
        write(app, "an older and much longer file " * 2000)
        before = os.stat(app).st_ino
        done = self.deploy()
        self.assertEqual(done.returncode, 0, done.stderr)
        for name in ("app.py", "code.py", os.path.join("screens", "clock.py"),
                     "pictures.py", os.path.join("art", "road.bin")):
            self.assertEqual(read(self.board, name), read(ROOT, name), name)
        self.assertEqual(os.stat(app).st_ino, before)
        self.assertFalse(os.path.exists(os.path.join(self.board, "tests")))
        self.assert_tidy()

    def test_bench_installs_the_bench_as_code_py(self):
        done = self.deploy("--bench")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(read(self.board, "code.py"),
                         read(ROOT, "tools", "bench", "code.py"))
        self.assert_tidy()

    def test_dry_run_copies_nothing(self):
        done = self.deploy("--dry-run")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.board, "app.py")))
        self.assert_tidy()

    def test_a_folder_where_a_file_belongs_is_named(self):
        os.makedirs(os.path.join(self.board, "app.py", "damaged"))
        done = self.deploy()
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("differs on the drive: app.py", done.stderr)
        self.assert_tidy()

    def test_a_copy_that_reports_success_but_differs_is_named(self):
        shim = os.path.join(self.folder, "bin")
        os.mkdir(shim)
        rsync = os.path.join(shim, "rsync")
        # The real rsync, then damage to one file once it is on the board.
        write(rsync, '#!/bin/sh\n"%s" "$@" || exit\n'
                     'if [ -f "%s/gfx.py" ]; then echo x >> "%s/gfx.py"; fi\n'
              % (shutil.which("rsync"), self.board, self.board))
        os.chmod(rsync, 0o755)
        done = self.deploy(path=shim)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("differs on the drive: gfx.py", done.stderr)
        self.assertNotIn("app.py", done.stderr)
        self.assert_tidy()


if __name__ == "__main__":
    unittest.main()
