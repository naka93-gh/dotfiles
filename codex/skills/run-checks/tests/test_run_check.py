"""一時ディレクトリ内で検証コマンドの実行と記録を確認する。"""

import json
import signal
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run-check.py"


class RunCheckTests(unittest.TestCase):
    """CLIの出力、終了コード、保存されたログを検証する。"""

    def setUp(self):
        """テストごとに作業場所とログの保存先を分ける。"""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name).resolve()
        self.session = self.cwd / "検証 ログ"
        self.session.mkdir()

    def invoke(self, *args):
        """利用時と同じ引数形式でCLIを呼び出す。"""
        return subprocess.run(
            [sys.executable, SCRIPT, self.session, *args],
            cwd=self.cwd, capture_output=True, text=True,
        )

    def check_result(self, process, expected):
        """呼び出し元に返されたパスから結果を読み込む。"""
        self.assertEqual(process.returncode, expected, process.stderr)
        path = Path(process.stdout.strip())
        self.assertEqual(path.name, "result.json")
        return path.parent, json.loads(path.read_text(encoding="utf-8"))

    def test_実行条件を記録し引数をそのまま渡す(self):
        arg = "空 白; $(echo hello) *"
        cmd = [sys.executable, "-c", "import sys; print(sys.argv[1])", arg]
        folder, result = self.check_result(self.invoke("before", "test", "--", *cmd), 0)
        self.assertEqual(folder, self.session / "before" / "001-test")
        self.assertEqual(result["command"], cmd)
        self.assertEqual(result["cwd"], str(self.cwd))
        self.assertEqual(result["mode"], "before")
        self.assertEqual(result["exit_code"], 0)
        self.assertIsNotNone(datetime.fromisoformat(result["started_at"]).tzinfo)
        self.assertGreaterEqual(result["duration_seconds"], 0)
        self.assertEqual((folder / "stdout.log").read_text(), arg + "\n")
        self.assertEqual((folder / "stderr.log").read_bytes(), b"")

    def test_失敗時も両ログを無加工で残す(self):
        code = "import os, sys; os.write(1, b'output'); os.write(2, bytes([255])); sys.exit(7)"
        proc = self.invoke("after", "lint", "--", sys.executable, "-c", code)
        folder, result = self.check_result(proc, 7)
        self.assertEqual(result["exit_code"], 7)
        self.assertEqual((folder / "stdout.log").read_bytes(), b"output")
        self.assertEqual((folder / "stderr.log").read_bytes(), bytes([255]))

    def test_再実行とモード変更で過去の結果を上書きしない(self):
        for mode, name, number in [
            ("after", "lint", 1), ("after", "test", 2),
            ("after", "test", 3), ("full", "test", 1),
        ]:
            proc = self.invoke(mode, name, "--", sys.executable, "-c", f"print({number})")
            folder, _ = self.check_result(proc, 0)
            self.assertEqual(folder, self.session / mode / f"{number:03}-{name}")
        old = self.session / "after/002-test/stdout.log"
        self.assertEqual(old.read_text(), "2\n")

    def test_コマンド起動失敗と検証失敗を区別する(self):
        proc = self.invoke("full", "build", "--", "./missing")
        folder, result = self.check_result(proc, 127)
        self.assertIsNone(result["exit_code"])
        self.assertIn("missing", result["launch_error"])
        self.assertIn("missing", (folder / "stderr.log").read_text())

    def test_シグナル終了を記録する(self):
        code = "import os, signal; os.kill(os.getpid(), signal.SIGTERM)"
        proc = self.invoke("after", "test", "--", sys.executable, "-c", code)
        _, result = self.check_result(proc, 128 + signal.SIGTERM)
        self.assertEqual(result["signal"], signal.SIGTERM)
        self.assertIsNone(result["exit_code"])

    def test_起動権限がない場合も記録する(self):
        path = self.cwd / "not-executable"
        path.touch(mode=0o600)
        proc = self.invoke("after", "lint", "--", str(path))
        _, result = self.check_result(proc, 126)
        self.assertIsNone(result["exit_code"])
        self.assertIn("launch_error", result)

    def test_不正な指定では実行しない(self):
        for args in [("bad", "test", "--"), ("after", "../x", "--"), ("after", "test")]:
            with self.subTest(args=args):
                proc = self.invoke(*args, sys.executable, "-c", "open('ran','w')")
                self.assertEqual(proc.returncode, 2)
        self.assertEqual(self.invoke("after", "test", "--").returncode, 2)
        self.assertFalse((self.cwd / "ran").exists())
        self.assertEqual(list(self.session.iterdir()), [])
