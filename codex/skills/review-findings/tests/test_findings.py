"""実際のGit作業ツリーとSQLiteを使ったCLIの結合テスト。"""

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts/findings.py"
ITEM = dict(severity="High", title="合計値が不正", file_path="src/a.py", line=2,
            issue="初期値が1", impact="合計が1多い", reason="空配列の結果が1", suggestion="0で初期化")
CREATE = ("create-review", "--task", "集計", "--target", "staged")
ADD = ("add", "--review", "1")
RID = "R-000001"


class FindingsTests(unittest.TestCase):
    """作業中のリポジトリを変更せず、各テストを独立させる。"""

    def setUp(self):
        """テスト専用のリポジトリに変更を用意する。"""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = self.root / "_docs/reviews/findings.sqlite3"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        self.git("init", "-q", "-b", "main")
        self.git("config", "core.excludesFile", os.devnull)
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.path = self.root / "test.txt"
        self.path.write_text("base")
        self.git("add", "test.txt")
        self.git("commit", "-qm", "base")
        self.path.write_text("staged")
        self.git("add", "test.txt")

    def git(self, *args):
        """テスト用Gitを実行する。"""
        return subprocess.check_output(["git", *args], cwd=self.root, env=self.env, text=True).strip()

    def call(self, *args, data=None, key=None, error=False, cwd=None):
        """CLIの終了コードとJSONの出力先を検証する。"""
        cmd = [sys.executable, CLI, *args]
        if args[0] in ("add", "create-review", "update"):
            cmd.extend(["--request-id", key or str(uuid.uuid4())])
        proc = subprocess.run(cmd, cwd=cwd or self.root, env=self.env, capture_output=True,
                              text=True, input=json.dumps(data))
        if error:
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse(proc.stdout)
            return json.loads(proc.stderr)["errors"]
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse(proc.stderr)
        return json.loads(proc.stdout)

    def change(self, state, **kwargs):
        """先頭の指摘に判断理由を付けて状態を更新する。"""
        return self.call("update", RID, "--status", state, "--reason", "確認済み", **kwargs)

    def test_Worktreeの差分を記録し削除後もメインから指摘を参照できる(self):
        linked = self.root / "作業 ツリー"
        self.git("worktree", "add", "-q", "-b", "feature", str(linked))
        (linked / "test.txt").write_text("feature")
        self.git("-C", str(linked), "add", "test.txt")

        review = self.call(*CREATE, cwd=linked)
        self.assertEqual(review["branch"], "feature")
        self.assertTrue(self.db.exists())
        self.assertFalse((linked / "_docs").exists())
        self.assertNotEqual(review["diff_hash"], self.call(*CREATE)["diff_hash"])
        self.assertNotIn("findings.sqlite3", self.git("status", "--porcelain", "-uall"))

        with ThreadPoolExecutor(max_workers=2) as pool:
            writes = [pool.submit(self.call, *ADD, data=[ITEM], cwd=root)
                      for root in (linked, self.root)]
            self.assertEqual({w.result()["ids"][0] for w in writes}, {RID, "R-000002"})
        self.assertEqual(self.call("summary", "--branch", "feature", cwd=linked)["total"], 2)
        self.git("-C", str(linked), "commit", "-qm", "feature")
        self.git("worktree", "remove", str(linked))
        self.assertEqual(self.call("summary", "--branch", "feature")["total"], 2)

    def test_別Worktreeからもメインで追跡中のDBへの書き込みを拒否する(self):
        linked = self.root / "linked"
        self.git("worktree", "add", "-q", "--detach", str(linked))
        self.db.parent.mkdir(parents=True)
        self.db.touch()
        self.git("add", "-f", str(self.db))
        errors = self.call(*CREATE, cwd=linked, error=True)
        self.assertIn("追跡", errors[0]["reason"])
        self.assertEqual(self.db.stat().st_size, 0)

    def test_初期化前の参照と誤操作では作成しない(self):
        self.assertEqual(self.call("list"), [])
        self.call("get", RID, error=True)
        self.call(*ADD, data=[ITEM], error=True)
        self.call(*CREATE, key="bad", error=True)
        self.assertFalse(self.db.parent.exists())

    def test_初期化と対象の識別と再送(self):
        key = str(uuid.uuid4())
        first = self.call(*CREATE, key=key)
        self.assertEqual(first["id"], 1)
        self.assertEqual(first["branch"], "main")
        self.assertEqual(first["head_commit"], self.git("rev-parse", "HEAD"))
        self.path.write_text("unstaged")
        self.assertEqual(first["diff_hash"], self.call(*CREATE)["diff_hash"])
        self.git("add", "test.txt")
        self.assertEqual(self.call(*CREATE, key=key), first)
        self.assertNotEqual(first["diff_hash"], self.call(*CREATE)["diff_hash"])
        self.call("create-review", "--task", "別件", "--target", "staged", key=key, error=True)
        self.assertNotIn("findings.sqlite3", self.git("status", "--porcelain", "-uall"))

    def test_全入力エラーを返して未登録(self):
        self.call(*CREATE)
        errors = self.call(*ADD, data=[ITEM, dict(ITEM, severity="bad"), dict(ITEM, title="")], error=True)
        self.assertEqual({e["index"] for e in errors}, {1, 2})
        self.assertEqual(self.call("list"), [])

    def test_途中で制約違反が起きても全件ロールバック(self):
        self.call(*CREATE)
        with sqlite3.connect(self.db) as db:
            db.execute("""CREATE TRIGGER stop BEFORE INSERT ON findings WHEN NEW.title='stop'
                          BEGIN SELECT RAISE(ABORT,'stop'); END""")
        key = str(uuid.uuid4())
        data = [ITEM, dict(ITEM, title="stop")]
        self.call(*ADD, data=data, key=key, error=True)
        self.assertEqual(self.call("list"), [])
        with sqlite3.connect(self.db) as db:
            db.execute("DROP TRIGGER stop")
        self.assertEqual(self.call(*ADD, data=data, key=key)["ids"], [RID, "R-000002"])

    def test_同じ要求は順不同のキーでも再登録しない(self):
        self.call(*CREATE)
        key = str(uuid.uuid4())
        first = self.call(*ADD, data=[ITEM], key=key)
        self.assertEqual(first, self.call(*ADD, data=[dict(reversed(list(ITEM.items())))], key=key))
        self.call(*ADD, data=[dict(ITEM, line=3)], key=key, error=True)
        self.assertEqual(len(self.call("list")), 1)

    def test_履歴と指摘は同時に更新される(self):
        self.call(*CREATE)
        self.call(*ADD, data=[ITEM])
        key = str(uuid.uuid4())
        first = self.change("fixed", key=key)
        self.change("deferred", error=True)
        self.change("open")
        self.assertEqual(first, self.change("fixed", key=key))
        self.assertEqual(self.call("get", RID)["status"], "open")
        self.change("resolved")
        self.change("open", error=True)
        history = self.call("history", RID)
        self.assertEqual([h["new_status"] for h in history], ["fixed", "open", "resolved"])
        self.assertEqual(history[0]["reason"], "確認済み")

    def test_重複と別タスクでの再発(self):
        self.call(*CREATE)
        self.call(*ADD, data=[ITEM, ITEM])
        self.call("update", "R-000002", "--status", "duplicate", "--reason", "同じ",
                  "--duplicate-of", RID)
        self.assertEqual(self.call("get", "R-000002")["duplicate_of"], RID)
        again = dict(ITEM, recurrence_of=RID)
        self.call(*ADD, data=[again], error=True)
        self.change("resolved")
        self.call(*ADD, data=[again], error=True)
        self.call(*CREATE)
        self.call("add", "--review", "2", data=[again])
        self.assertEqual(self.call("get", "R-000003")["recurrence_of"], RID)
        self.assertEqual(self.call("get", RID)["status"], "resolved")

    def test_ファイル入力と絞り込みと集計(self):
        self.call(*CREATE)
        (self.root / "items.json").write_text(json.dumps([ITEM, dict(ITEM, severity="Low")]))
        self.call(*ADD, "--file", "items.json")
        self.change("deferred")
        args = ("--review", "1", "--branch", "main", "--status", "open", "--file", "src/a.py")
        self.assertEqual(self.call("list", *args, "--severity", "High"), [])
        self.assertEqual(self.call("list", *args)[0]["id"], "R-000002")
        self.assertEqual(self.call("summary", *args)["by_severity"], {"Low": 1})
        self.assertEqual(self.call("summary")["by_status"], {"deferred": 1, "open": 1})
        self.assertEqual(len(self.call("list", "--limit", "1")), 1)

    def test_同じタスクのステップとブランチを区別し指摘なしでも復元できる(self):
        key = str(uuid.uuid4())
        first = self.call(*CREATE, "--step-id", "STEP-001", key=key)
        self.assertEqual(first["step_id"], "STEP-001")
        self.assertEqual(self.call(*CREATE, "--step-id", "STEP-001", key=key), first)
        self.call(*CREATE, "--step-id", "STEP-002", key=key, error=True)
        self.call(*ADD, data=[ITEM])
        second = self.call(*CREATE, "--step-id", "STEP-002")
        branch = self.call("create-review", "--task", "集計", "--target", "branch", "--base", "HEAD")
        self.assertIsNone(branch["step_id"])
        self.call("create-review", "--task", "別件", "--target", "staged", "--step-id", "STEP-001")
        self.call("add", "--review", "4", data=[ITEM])
        self.assertEqual(self.call("reviews", "--task", "集計"), [first, second, branch])
        args = ("--task", "集計", "--step-id", "STEP-001")
        self.assertEqual(self.call("reviews", *args), [first])
        self.assertEqual(self.call("summary", *args)["total"], 1)
        self.assertEqual(self.call("list", *args)[0]["id"], RID)
        self.assertEqual(self.call("summary", "--step-id", "STEP-002")["total"], 0)

    def test_不正なステップ指定を拒否(self):
        self.call(*CREATE, "--step-id", " ", error=True)
        self.call("create-review", "--task", "集計", "--target", "branch", "--base", "HEAD",
                  "--step-id", "STEP-001", error=True)
        self.assertEqual(self.call("reviews", "--task", "集計"), [])
        self.assertFalse(self.db.exists())

    def test_旧版の参照は無変更で更新失敗時は移行も取り消す(self):
        key = str(uuid.uuid4())
        original = self.call(*CREATE, key=key)
        self.call(*ADD, data=[ITEM])
        self.change("fixed")
        history = self.call("history", RID)
        # 旧版に存在しなかった列と初回応答のキーを除き、当時の要求を再送する。
        legacy = {k: v for k, v in original.items() if k != "step_id"}
        with sqlite3.connect(self.db) as db:
            db.execute("ALTER TABLE reviews DROP COLUMN step_id")
            db.execute("UPDATE requests SET response=? WHERE request_id=?", (json.dumps(legacy), key))
            db.execute("PRAGMA user_version=1")
        before = self.db.read_bytes()
        self.assertEqual(self.call("reviews", "--task", "集計"), [original])
        self.assertEqual(self.call("list", "--step-id", "STEP-001"), [])
        self.assertEqual(self.call("summary", "--task", "集計")["total"], 1)
        self.assertEqual(self.db.read_bytes(), before)
        self.call("add", "--review", "99", data=[ITEM], error=True)
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertNotIn("step_id", [r[1] for r in db.execute("PRAGMA table_info(reviews)")])
        self.assertEqual(self.call(*CREATE, key=key), legacy)
        self.assertEqual(self.call(*CREATE, "--step-id", "STEP-001")["id"], 2)
        self.assertEqual(self.call("history", RID), history)
        self.assertEqual(self.call("get", RID)["status"], "fixed")
        self.assertEqual(self.call("add", "--review", "2", data=[ITEM])["ids"], ["R-000002"])
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_別バージョンは変更しない(self):
        self.call(*CREATE)
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
            db.execute("PRAGMA user_version=3")
        before = self.db.read_bytes()
        self.call(*CREATE, error=True)
        self.call("list", error=True)
        self.assertEqual(before, self.db.read_bytes())

    def test_並行登録と同時再送(self):
        self.call(*CREATE)
        keys = [str(uuid.uuid4()) for _ in range(6)]
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = [pool.submit(self.call, *ADD, data=[ITEM], key=k) for k in keys * 2]
        ids = [f.result()["ids"][0] for f in futures]
        self.assertEqual(ids[:6], ids[6:])
        self.assertEqual(len(set(ids)), 6)
        self.assertEqual(self.call("summary")["total"], 6)

    def test_ブランチ差分とコミット差分と初回コミット(self):
        base = self.git("rev-parse", "HEAD")
        self.git("switch", "-qc", "feature/a")
        self.git("commit", "-qm", "change")
        branch = self.call("create-review", "--task", "a", "--target", "branch", "--base", "main")
        commit = self.call("create-review", "--task", "b", "--target", "commit", "--commit", "HEAD")
        self.assertEqual(branch["base_commit"], base)
        self.assertEqual(branch["diff_hash"], commit["diff_hash"])
        first = self.call("create-review", "--task", "c", "--target", "commit", "--commit", base)
        self.assertIsNone(first["base_commit"])
        self.assertNotEqual(first["diff_hash"], commit["diff_hash"])

    def test_未追跡ファイルと対象パスを区別する(self):
        args = ("create-review", "--task", "a", "--target", "unstaged")
        new = self.root / "日本 語.txt"
        new.write_text("before")
        old = self.call(*args)
        new.write_text("after")
        self.assertNotEqual(old["diff_hash"], self.call(*args)["diff_hash"])
        self.assertEqual(self.call(*CREATE)["diff_hash"], self.call(
            "create-review", "--task", "a", "--target", "all", "--path", "test.txt")["diff_hash"])

    def test_履歴の登録に失敗したら状態も戻す(self):
        self.call(*CREATE)
        self.call(*ADD, data=[ITEM])
        with sqlite3.connect(self.db) as db:
            db.execute("""CREATE TRIGGER stop BEFORE INSERT ON finding_histories
                          BEGIN SELECT RAISE(ABORT,'stop'); END""")
        self.change("fixed", error=True)
        self.assertEqual(self.call("get", RID)["status"], "open")
        self.assertEqual(self.call("history", RID), [])

    def test_指摘内容の訂正と自己参照を拒否する(self):
        self.call(*CREATE)
        self.call(*ADD, data=[ITEM])
        self.call("update", RID, "--status", "duplicate", "--reason", "同じ",
                  "--duplicate-of", RID, error=True)
        self.call("update", RID, "--status", "fixed", "--reason", "対処", "--title", "訂正", error=True)
        self.assertEqual(self.call("get", RID)["title"], ITEM["title"])
        self.assertEqual(self.call("history", RID), [])

    def test_初期化も同じ要求なら一度だけ(self):
        key = str(uuid.uuid4())
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(self.call, *CREATE, key=key) for _ in range(4)]
        self.assertEqual([f.result()["id"] for f in futures], [1] * 4)
        self.assertEqual(self.call(*CREATE)["id"], 2)

    def test_再評価と対応コミットの記録(self):
        self.call(*CREATE)
        self.call(*ADD, data=[ITEM])
        for state in ("deferred", "open", "rejected", "open"):
            self.change(state)
        self.call("update", RID, "--status", "fixed", "--reason", "直した", "--commit", "HEAD")
        self.change("resolved")
        history = self.call("history", RID)
        self.assertEqual(history[-2]["commit_hash"], self.git("rev-parse", "HEAD"))
        self.assertEqual(history[-1]["previous_status"], "fixed")

    def test_既存の除外設定とDBを保護する(self):
        self.db.parent.mkdir(parents=True)
        ignore = self.db.parent / ".gitignore"
        ignore.write_text("# keep\n")
        self.call(*CREATE, error=True)
        self.assertEqual(ignore.read_text(), "# keep\n")
        self.assertFalse(self.db.exists())
        ignore.write_text("findings.sqlite3*\n")
        self.db.write_bytes(b"not a database")
        self.call(*CREATE, error=True)
        self.assertEqual(self.db.read_bytes(), b"not a database")
