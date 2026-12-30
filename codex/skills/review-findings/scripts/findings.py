#!/usr/bin/env python3
"""Gitリポジトリ単位でレビューと指摘履歴を管理する。"""

import argparse
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DATABASE = Path("_docs/reviews/findings.sqlite3")
SEVERITIES = ("Critical", "High", "Medium", "Low", "Info")
TRANSITIONS = {
    "open": ("fixed", "resolved", "rejected", "deferred", "duplicate"),
    "fixed": ("open", "resolved"),
    "deferred": ("open",),
    "rejected": ("open",),
    "resolved": (),
    "duplicate": (),
}
WRITES = ("create-review", "add", "update")


class Parser(argparse.ArgumentParser):
    """引数エラーも他の入力エラーと同じJSON形式で返す。"""

    def error(self, message):
        """argparseの通常のエラー出力を抑える。"""
        raise ValueError(message)


def positive(value):
    """SQLiteの正の整数IDとして扱える値に限定する。"""
    number = int(value)
    if not 0 < number < 2**63:
        raise ValueError("正の整数を指定してください")
    return number


def finding_id(value):
    """表示用の指摘IDを整数に変換する。"""
    if not isinstance(value, str) or not re.fullmatch(r"R-[0-9]{6,19}", value):
        raise ValueError("R-000001形式で指摘IDを指定してください")
    return positive(value[2:])


def label(number):
    """DB内部の番号を最低6桁の表示用IDにする。"""
    return f"R-{number:06d}"


def text(value):
    """空白だけの入力を拒否し、元の文字列を保持する。"""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("空でない文字列が必要です")
    return value


def parse_args():
    """操作と共通の検索条件・要求IDを定義する。"""
    parser = Parser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="operation", required=True)
    create = commands.add_parser("create-review", allow_abbrev=False)
    create.add_argument("--task", required=True, type=text)
    create.add_argument("--target", required=True, choices=("staged", "unstaged", "all", "branch", "commit"))
    # v1の要求を再送しても入力ハッシュが変わらないよう、未指定のキーを作らない。
    create.add_argument("--step-id", type=text, default=argparse.SUPPRESS)
    create.add_argument("--base", type=text)
    create.add_argument("--commit", type=text)
    create.add_argument("--path", type=text)
    add = commands.add_parser("add", allow_abbrev=False)
    add.add_argument("--review", type=positive, required=True)
    add.add_argument("--file", type=Path)
    change = commands.add_parser("update", allow_abbrev=False)
    change.add_argument("--status", choices=TRANSITIONS, required=True)
    change.add_argument("--reason", type=text, required=True)
    change.add_argument("--commit", type=text)
    change.add_argument("--duplicate-of", type=finding_id)
    for command in (create, add, change):
        command.add_argument("--request-id", type=uuid.UUID, required=True)
    for command in (change, commands.add_parser("get"), commands.add_parser("history")):
        command.add_argument("id", type=finding_id)
    listing = commands.add_parser("list", allow_abbrev=False)
    listing.add_argument("--limit", type=positive)
    for command in (listing, commands.add_parser("summary", allow_abbrev=False)):
        command.add_argument("--review", type=positive)
        command.add_argument("--status", choices=TRANSITIONS)
        command.add_argument("--severity", choices=SEVERITIES)
        command.add_argument("--file")
        command.add_argument("--branch")
        command.add_argument("--task", type=text)
        command.add_argument("--step-id", type=text)
    reviews = commands.add_parser("reviews", allow_abbrev=False)
    reviews.add_argument("--task", required=True, type=text)
    reviews.add_argument("--step-id", type=text)
    args = parser.parse_args()
    if args.operation == "create-review" and hasattr(args, "step_id") and args.target != "staged":
        raise ValueError("--step-idはステップ単位のstagedレビューに指定してください")
    return args


def git(*args):
    """Gitの出力を差分やファイル名のバイト列のまま返す。"""
    result = subprocess.run(["git", "--literal-pathspecs", *args], input=b"", capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip() or "Git操作に失敗しました")
    return result.stdout


def commit_id(ref):
    """リビジョンを登録時点のコミットに固定する。"""
    return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()


def snapshot(args):
    """レビュー対象のGit差分と未追跡ファイルから初回の識別情報を求める。"""
    if (args.target == "branch") != bool(args.base) or (args.target == "commit") != bool(args.commit):
        raise ValueError("branchには--base、commitには--commitだけを指定してください")
    branch = git("branch", "--show-current").decode().strip() or None
    head = commit_id(args.commit) if args.commit else (
        commit_id("HEAD") if git("rev-parse", "--revs-only", "HEAD").strip() else None)
    paths = [args.path] if args.path else []
    base = None
    options = ["--no-ext-diff", "--no-textconv", "--no-color", "--binary"]
    if args.target == "branch":
        if not head:
            raise ValueError("比較対象のHEADがありません")
        base = git("merge-base", commit_id(args.base), head).decode().strip()
        options.extend([base, head])
    elif args.target == "commit":
        parents = git("rev-list", "--parents", "-n", "1", head).decode().split()[1:]
        base = parents[0] if parents else None
        options.extend([base or git("hash-object", "-t", "tree", "--stdin").decode().strip(), head])
    elif args.target == "staged":
        options.append("--cached")
    elif args.target == "all":
        if not head:
            raise ValueError("初回コミット前はstagedとunstagedを分けて指定してください")
        options.append(head)

    diff = git("diff", *options, "--", *paths)
    checksum = hashlib.sha256(diff)
    if args.target in ("unstaged", "all"):
        # 未追跡ファイルはgit diffに含まれない。リンク先のデータは読み込まない。
        untracked = git("ls-files", "--others", "--exclude-standard", "-z", "--", *paths)
        if untracked:
            for name in untracked.rstrip(b"\0").split(b"\0"):
                file = Path(os.fsdecode(name))
                content = hashlib.sha256()
                if file.is_symlink():
                    content.update(b"L" + os.fsencode(os.readlink(file)))
                elif file.is_file():
                    content.update(b"F")
                    with file.open("rb") as stream:
                        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                            content.update(chunk)
                else:
                    raise ValueError("未追跡の特殊ファイルを確認してください")
                checksum.update(b"\0" + name + b"\0" + content.digest())
    return branch, base, head, checksum.hexdigest()


def validate(items):
    """一括登録前に全指摘を検査し、項目ごとにエラーを集める。"""
    if not isinstance(items, list) or not items:
        raise ValueError("指摘を1件以上含むJSON配列が必要です")
    errors = []
    strings = {"title", "file_path", "reviewer", "issue", "impact", "reason", "suggestion"}
    allowed = strings | {"severity", "line", "round", "recurrence_of"}
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            errors.append(dict(index=index, field=None, reason="オブジェクトが必要です"))
            continue
        required = {"title"}
        if item.get("severity") in SEVERITIES[:3]:
            required.update(("issue", "impact", "reason", "suggestion"))
        problems = {k: "未定義の項目" for k in item.keys() - allowed}
        for field in strings:
            value = item.get(field)
            if (value is not None or field in required) and not (isinstance(value, str) and value.strip()):
                problems[field] = "空でない文字列が必要です"
        if item.get("severity") not in SEVERITIES:
            problems["severity"] = "未定義の重要度"
        for field, maximum in (("round", 3), ("line", 2**63 - 1)):
            value = item.get(field, 1)
            if field == "line" and value is None:
                continue
            if type(value) is not int or not 1 <= value <= maximum:
                problems[field] = "範囲外の値です"
        if item.get("line") is not None and not item.get("file_path"):
            problems["file_path"] = "行番号には対象ファイルが必要です"
        if item.get("recurrence_of") is not None:
            try:
                finding_id(item["recurrence_of"])
            except ValueError as error:
                problems["recurrence_of"] = str(error)
        errors.extend(dict(index=index, field=k, reason=v) for k, v in sorted(problems.items()))
    return errors


def get_finding(db, number):
    """対象の指摘を取得し、存在しないIDはエラーにする。"""
    row = db.execute("SELECT * FROM findings WHERE id=?", (number,)).fetchone()
    if not row:
        raise ValueError(f"指摘が存在しません: {label(number)}")
    return row


def display(row):
    """指摘と関連先のIDを表示用の形式に変換する。"""
    item = dict(row)
    for field in ("id", "duplicate_of", "recurrence_of"):
        if item[field] is not None:
            item[field] = label(item[field])
    return item


def read_data(db, args, version):
    """指摘、状態履歴、絞り込み結果、集計のいずれかを返す。"""
    if args.operation in ("get", "history"):
        row = get_finding(db, args.id)
        if args.operation == "get":
            return display(row)
        history = db.execute("SELECT * FROM finding_histories WHERE finding_id=? ORDER BY id", (args.id,))
        return [dict(record, finding_id=label(args.id)) for record in history]

    # 参照専用のv1には書き込まず、既存のレビューをステップ未指定として読む。
    source = "reviews" if version == 2 else "(SELECT *, NULL AS step_id FROM reviews)"
    if args.operation == "reviews":
        query = f"SELECT * FROM {source} WHERE task_name=? AND (? IS NULL OR step_id=?) ORDER BY id"
        return [dict(row) for row in db.execute(query, (args.task, args.step_id, args.step_id))]

    # 一覧と集計で同じ検索条件を使う。列名は固定し、値だけをバインドする。
    filters = {"f.review_id": args.review, "f.status": args.status, "f.severity": args.severity,
               "f.file_path": args.file, "r.branch": args.branch,
               "r.task_name": args.task, "r.step_id": args.step_id}
    sql = f" FROM findings f JOIN {source} r ON r.id=f.review_id WHERE 1=1"
    values = []
    for column, value in filters.items():
        if value is not None:
            sql += f" AND {column}=?"
            values.append(value)
    if args.operation == "list":
        query = "SELECT f.*" + sql + " ORDER BY f.id LIMIT ?"
        return [display(row) for row in db.execute(query, values + [args.limit or -1])]

    severity, status = {}, {}
    query = "SELECT f.severity, f.status, count(*)" + sql + " GROUP BY f.severity, f.status"
    for level, state, count in db.execute(query, values):
        severity[level] = severity.get(level, 0) + count
        status[state] = status.get(state, 0) + count
    return dict(total=sum(status.values()), by_severity=severity, by_status=status)


def add_findings(db, args, now):
    """再発元を確認し、一括登録したIDを入力順で返す。"""
    if not db.execute("SELECT 1 FROM reviews WHERE id=?", (args.review,)).fetchone():
        raise ValueError("レビューが存在しません")
    ids = []
    for index, item in enumerate(args.items):
        source = None
        if item.get("recurrence_of"):
            source = finding_id(item["recurrence_of"])
            old = get_finding(db, source)
            if old["status"] != "resolved" or old["review_id"] == args.review:
                raise ValueError(f"index={index}: 再発元は別レビューの解決済み指摘を指定してください")
        cursor = db.execute("""
            INSERT INTO findings (review_id,severity,title,file_path,line,issue,impact,reason,
                suggestion,round,reviewer,recurrence_of,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (args.review, item["severity"], item["title"], item.get("file_path"), item.get("line"),
             item.get("issue"), item.get("impact"), item.get("reason"), item.get("suggestion"),
             item.get("round", 1), item.get("reviewer"), source, now, now))
        ids.append(label(cursor.lastrowid))
    return {"ids": ids}


def update_finding(db, args, now):
    """状態と関連先だけを変更し、判断理由を履歴に追記する。"""
    current = get_finding(db, args.id)["status"]
    if args.status not in TRANSITIONS[current]:
        raise ValueError(f"許可されていない遷移です: {current} → {args.status}")
    if (args.status == "duplicate") != bool(args.duplicate_of):
        raise ValueError("duplicateの場合のみ--duplicate-ofが必要です")
    if args.duplicate_of:
        original = get_finding(db, args.duplicate_of)
        if args.id == args.duplicate_of or original["status"] == "duplicate":
            raise ValueError("重複元には自身や重複済みの指摘を指定できません")
        if db.execute("SELECT 1 FROM findings WHERE duplicate_of=?", (args.id,)).fetchone():
            raise ValueError("他の指摘の重複元です")
    commit = commit_id(args.commit) if args.commit else None
    db.execute("UPDATE findings SET status=?, duplicate_of=?, updated_at=? WHERE id=?",
               (args.status, args.duplicate_of, now, args.id))
    db.execute("""INSERT INTO finding_histories
                  (finding_id,previous_status,new_status,reason,commit_hash,created_at)
                  VALUES (?,?,?,?,?,?)""", (args.id, current, args.status, args.reason, commit, now))
    return display(get_finding(db, args.id))


def encode(value):
    """要求の比較と出力にキー順を統一したJSONを使う。"""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def write_data(db, args):
    """同一要求の再送を判別し、操作結果と要求を同じトランザクションに保存する。"""
    key = str(args.request_id)
    payload = {k: v for k, v in vars(args).items() if k not in ("request_id", "file")}
    fingerprint = hashlib.sha256(encode(payload).encode()).hexdigest()
    old = db.execute("SELECT * FROM requests WHERE request_id=?", (key,)).fetchone()
    if old:
        if old["input_hash"] != fingerprint:
            raise ValueError("同じ要求IDで入力が異なります")
        return json.loads(old["response"])

    now = datetime.now(timezone.utc).isoformat()
    if args.operation == "create-review":
        branch, base, head, checksum = snapshot(args)
        cursor = db.execute("""INSERT INTO reviews
            (task_name,branch,target_type,base_commit,head_commit,diff_hash,created_at,step_id)
            VALUES (?,?,?,?,?,?,?,?)""",
            (args.task, branch, args.target, base, head, checksum, now, getattr(args, "step_id", None)))
        result = dict(db.execute("SELECT * FROM reviews WHERE id=?", (cursor.lastrowid,)).fetchone())
    elif args.operation == "add":
        result = add_findings(db, args, now)
    else:
        result = update_finding(db, args, now)
    db.execute("INSERT INTO requests (request_id,operation,input_hash,response,created_at) VALUES (?,?,?,?,?)",
               (key, args.operation, fingerprint, encode(result), now))
    return result


def main_worktree():
    """Gitが先頭に返すメインWorktreeを共有DBの基点にする。"""
    entry = git("worktree", "list", "--porcelain", "-z").split(b"\0\0", 1)[0]
    path, _, fields = entry.partition(b"\0")
    label, _, name = path.partition(b" ")
    root = Path(os.fsdecode(name))
    if label != b"worktree" or not root.is_absolute() or b"bare" in fields.split(b"\0"):
        raise ValueError("メインWorktreeを特定できません")
    return root


def storage_ignored(root, paths):
    """DBだけでなくSQLiteが一時的に作るファイルの除外も確認する。"""
    result = subprocess.run(["git", "-C", root, "check-ignore", "-z", "--stdin"],
                            input=b"".join(os.fsencode(path) + b"\0" for path in paths),
                            capture_output=True)
    if result.returncode not in (0, 1):
        raise ValueError("Gitの除外設定を確認できません")
    return result.stdout.count(b"\0") == len(paths)


def prepare_storage(root):
    """Git管理外にDBと補助ファイルの保存場所を用意する。"""
    paths = [str(DATABASE) + suffix for suffix in ("", "-journal", "-wal", "-shm")]
    if git("-C", root, "ls-files", "--", *paths):
        raise ValueError("DBがGitで追跡されています")
    (root / DATABASE.parent).mkdir(mode=0o700, parents=True, exist_ok=True)
    if not storage_ignored(root, paths):
        # プロジェクト全体の除外設定や既存の.gitignoreは書き換えない。
        ignore = root / DATABASE.parent / ".gitignore"
        try:
            with ignore.open("x", encoding="utf-8") as file:
                file.write("/findings.sqlite3\n/findings.sqlite3-*\n/.gitignore\n")
        except FileExistsError:
            pass
        if not storage_ignored(root, paths):
            raise ValueError("DBをGitの管理対象外にしてください")


def execute(args):
    """実行元の差分を対象に、リポジトリ共通のDBで更新を排他制御する。"""
    os.chdir(os.fsdecode(git("rev-parse", "--show-toplevel").rstrip(b"\n")))
    root = main_worktree()
    database = root / DATABASE
    if database.parent.resolve() != database.parent or database.is_symlink():
        raise ValueError("DB保存先のシンボリックリンクを確認してください")
    writing = args.operation in WRITES
    if writing and (args.operation == "create-review" or database.exists()):
        prepare_storage(root)
    elif not database.exists():
        if args.operation in ("list", "reviews"):
            return []
        if args.operation == "summary":
            return dict(total=0, by_severity={}, by_status={})
        raise ValueError("レビューDBがありません")

    mode = "rwc" if args.operation == "create-review" else ("rw" if writing else "ro")
    with closing(sqlite3.connect(f"{database.as_uri()}?mode={mode}", uri=True, isolation_level=None)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        # 要求ID照合より前に書き込み権を確保し、同時再送でも一度だけ登録する。
        db.execute("BEGIN IMMEDIATE" if writing else "BEGIN")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0 and args.operation == "create-review" and not db.execute(
                "SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
            # executescriptの暗黙コミットを避け、初期化も初回登録とまとめて確定する。
            sql = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
            statement = ""
            for line in sql.splitlines(keepends=True):
                statement += line
                if sqlite3.complete_statement(statement):
                    db.execute(statement)
                    statement = ""
            version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 1 and writing:
            # 更新と同じトランザクションで列を追加し、更新失敗時は版も含めて元に戻す。
            db.execute("ALTER TABLE reviews ADD COLUMN step_id TEXT")
            db.execute("PRAGMA user_version=2")
            version = 2
        if version not in (1, 2):
            raise ValueError(f"未対応のスキーマバージョンです: {version}")

        # 例外時はclosingによる切断で未確定の更新を破棄する。
        result = write_data(db, args) if writing else read_data(db, args, version)
        db.execute("COMMIT")
        return result


def main():
    """入力を検証し、結果とエラーを別の出力先に返す。"""
    try:
        args = parse_args()
        if args.operation == "add":
            args.items = json.loads(args.file.read_text(encoding="utf-8")) if args.file else json.load(sys.stdin)
            errors = validate(args.items)
            if errors:
                print(encode({"errors": errors}), file=sys.stderr)
                return 2
        print(encode(execute(args)))
        return 0
    except (ValueError, OSError, sqlite3.Error) as error:
        print(encode({"errors": [{"reason": str(error)}]}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
