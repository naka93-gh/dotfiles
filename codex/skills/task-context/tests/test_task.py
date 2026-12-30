"""一時リポジトリでタスクCLIの保存結果とJSON応答を検証する。"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts/task.py"
CREATE = ("create", "--type", "task", "--slug", "fix-input", "--title", "入力を修正")


class TaskTests(unittest.TestCase):
    """ユーザーのGit設定と作業ファイルから分離したCLIテスト。"""

    def setUp(self):
        """初回コミット前のmainを用意する。"""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "日本 語"
        self.root.mkdir()
        self.tasks = self.root / "_docs/tasks"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        self.git("init", "-q", "-b", "main")
        self.git("config", "core.excludesFile", os.devnull)
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")

    def git(self, *args):
        """テスト用リポジトリにGit操作を行う。"""
        return subprocess.check_output(["git", *args], cwd=self.root, env=self.env, text=True).strip()

    def call(self, *args, cwd=None, error=False):
        """成功と失敗の出力先・JSON形式を検証する。"""
        p = subprocess.run([sys.executable, CLI, *args], cwd=cwd or self.root,
                           env=self.env, capture_output=True, text=True)
        if error:
            self.assertNotEqual(p.returncode, 0)
            self.assertFalse(p.stdout)
            self.assertTrue(json.loads(p.stderr)["errors"][0]["reason"])
            return
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertFalse(p.stderr)
        return json.loads(p.stdout)

    def test_初回コミット前と参照時の副作用(self):
        self.assertEqual(self.call("root"), {"root": str(self.root)})
        self.assertEqual(self.call("list"), [])
        self.assertFalse(self.tasks.exists())
        task = self.call(*CREATE)
        self.assertIsNone(task["baseCommit"])
        self.assertEqual(task["baseBranch"], "main")
        self.assertEqual(self.call("get", task["id"]), task)
        self.assertEqual(self.git("status", "--porcelain", "-uall"), "")

    def test_整形後の基準点と完了再開の冪等性(self):
        self.git("commit", "-qm", "style: 整形", "--allow-empty")
        task = self.call(*CREATE)
        key = task["id"]
        self.assertEqual(task["baseCommit"], self.git("rev-parse", "HEAD"))
        self.git("commit", "-qm", "別件", "--allow-empty")
        done = self.call("complete", key)
        self.assertTrue(done["completedAt"])
        self.assertEqual(self.call("complete", key), done)
        self.assertEqual(self.call("list", "--active"), [])
        updated = self.call("update", key, "--title", "新しい題名")
        self.assertEqual(updated, dict(done, title="新しい題名"))
        self.assertEqual(self.call("reopen", key), dict(task, title="新しい題名"))
        self.assertEqual(self.call("reopen", key), dict(task, title="新しい題名"))

    def test_別Worktreeで作成してもメインに保存し実行元のブランチで検索できる(self):
        self.git("commit", "-qm", "base", "--allow-empty")
        linked = self.root.parent / "linked"
        self.git("worktree", "add", "-q", "-b", "feature/test", str(linked))
        self.git("-C", str(linked), "commit", "-qm", "style: 整形", "--allow-empty")
        self.call(*CREATE)
        task = self.call("create", "--type", "feature", "--slug", "add", "--title", "追加",
                         "--base-branch", "main", cwd=linked)
        self.assertEqual(task["baseCommit"], self.git("-C", str(linked), "rev-parse", "HEAD"))
        self.assertEqual(task["baseBranch"], "main")
        self.assertEqual(self.call("list", "--branch", "feature/test", "--type", "feature"), [task])
        self.assertEqual(self.call("root", cwd=linked), {"root": str(self.root)})
        self.assertFalse((linked / "_docs").exists())
        self.git("worktree", "remove", str(linked))
        self.assertEqual(self.call("get", task["id"]), task)

    def test_同じ秒の同名タスクは連番で既存の内容を保護する(self):
        # 秒境界に依存しないよう、このケースだけ時計を固定して実行する。
        code = """
import datetime
import task
from unittest.mock import patch
with patch.object(task, 'datetime', wraps=datetime.datetime) as clock:
    clock.now.return_value = datetime.datetime(2026, 12, 30, 10, 30, 15)
    task.main()
"""
        env = dict(self.env, PYTHONPATH=str(CLI.parent))
        ids = []
        for _ in range(3):
            raw = subprocess.check_output([sys.executable, "-B", "-c", code, *CREATE],
                                          env=env, cwd=self.root)
            ids.append(json.loads(raw)["id"])
        self.assertEqual(ids, [ids[0], ids[0] + "-2", ids[0] + "-3"])
        self.assertEqual(len(self.call("list")), 3)

    def test_タスク本体の不正なリンクを拒否する(self):
        task = self.call(*CREATE)
        path = self.tasks / task["id"] / "task.json"
        target = self.root / "copy.json"
        path.rename(target)
        path.symlink_to(target)
        self.call("update", task["id"], "--title", "変更", error=True)
        self.assertEqual(json.loads(target.read_text()), task)

    def test_並行作成と部分更新で情報を失わない(self):
        with ThreadPoolExecutor(max_workers=5) as pool:
            jobs = [pool.submit(self.call, *CREATE) for _ in range(5)]
            keys = {job.result()["id"] for job in jobs}
            self.assertEqual(len(keys), 5)
            key = next(iter(keys))
            title = pool.submit(self.call, "update", key, "--title", "変更")
            desc = pool.submit(self.call, "update", key, "--description", "補足")
            title.result()
            desc.result()
        result = self.call("get", key)
        self.assertEqual((result["title"], result["description"]), ("変更", "補足"))
        self.assertEqual(len(self.call("list")), 5)

    def test_不正な入力と破損データを上書きしない(self):
        self.call("create", "--type", "task", "--slug", "../bad", "--title", "禁止", error=True)
        self.call("get", "../x", error=True)
        key = self.call(*CREATE)["id"]
        self.call("update", key, error=True)
        self.call("update", key, "--title", "  ", error=True)
        self.call("update", key, "--branch", "other", error=True)
        path = self.tasks / key / "task.json"
        original = json.loads(path.read_text())
        for raw in ("{", "{}", json.dumps(dict(original, schemaVersion=2)),
                    json.dumps(dict(original, id="other")), json.dumps(dict(original, completedAt=3))):
            path.write_text(raw)
            self.call("complete", key, error=True)
            self.assertEqual(path.read_text(), raw)

    def test_リンク先に保存しない(self):
        (self.root / "_docs").symlink_to(self.root.parent)
        self.call(*CREATE, error=True)
        self.assertFalse((self.root.parent / "tasks").exists())

    def test_失敗時に既存の除外設定を上書きしない(self):
        self.tasks.mkdir(parents=True)
        ignore = self.tasks / ".gitignore"
        ignore.write_text("# keep")
        self.call(*CREATE, error=True)
        self.assertEqual(ignore.read_text(), "# keep")
        self.assertEqual(self.call("list"), [])

    def test_リリース作成には基準ブランチが必要(self):
        args = ("create", "--type", "release", "--slug", "release", "--title", "統合")
        self.git("commit", "-qm", "base", "--allow-empty")
        self.git("checkout", "-qb", "release/v1")
        self.call(*args, error=True)
        task = self.call(*args, "--base-branch", "main")
        self.assertEqual(task["baseBranch"], "main")
        self.assertEqual(self.call("list", "--type", "release", "--active"), [task])

    def test_追跡済みの文書があれば保護する(self):
        self.tasks.mkdir(parents=True)
        path = self.tasks / "plan.md"
        path.write_text("keep")
        self.git("add", str(path))
        self.call(*CREATE, error=True)
        self.assertEqual(path.read_text(), "keep")
