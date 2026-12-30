#!/usr/bin/env python3
"""メインWorktreeでタスクの基本情報を管理する。"""

import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from itertools import count
from pathlib import Path

TYPES = ("task", "feature", "release")
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
IDENTIFIER = rf"[0-9]{{8}}-[0-9]{{6}}-{SLUG}"
DIRECTORY = Path("_docs/tasks")


class Parser(argparse.ArgumentParser):
    """入力エラーの出力形式を統一する。"""

    def error(self, message):
        """呼び出し元でJSONに変換する。"""
        raise ValueError(message)


def parse_args():
    """操作ごとに受け付ける引数を限定する。"""
    parser = Parser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("root")
    create = commands.add_parser("create", allow_abbrev=False)
    create.add_argument("--type", required=True, choices=TYPES)
    create.add_argument("--slug", required=True)
    create.add_argument("--title", required=True)
    create.add_argument("--description")
    create.add_argument("--base-branch")
    listing = commands.add_parser("list", allow_abbrev=False)
    listing.add_argument("--type", choices=TYPES)
    listing.add_argument("--branch")
    listing.add_argument("--active", action="store_true")
    for name in ("get", "complete", "reopen", "update"):
        command = commands.add_parser(name, allow_abbrev=False)
        command.add_argument("id")
        if name == "update":
            command.add_argument("--title")
            command.add_argument("--description")
    return parser.parse_args()


def git(*args):
    """Gitの失敗を空の結果と区別して返す。"""
    proc = subprocess.run(["git", *args], capture_output=True)
    if proc.returncode:
        raise ValueError(proc.stderr.decode(errors="replace").strip() or "Git操作に失敗しました")
    return os.fsdecode(proc.stdout).removesuffix("\n")


def main_worktree():
    """ブランチ名に依存せず、先頭レコードから共有先を決める。"""
    entry = git("worktree", "list", "--porcelain", "-z").split("\0\0", 1)[0]
    header, *fields = entry.split("\0")
    root = Path(header.removeprefix("worktree "))
    if not root.is_absolute() or "bare" in fields or not root.is_dir():
        raise ValueError("メインWorktreeを確認できません")
    return root


def validate(task, key):
    """未知の形式や破損データを更新前に検出する。"""
    if not isinstance(task, dict) or type(task.get("schemaVersion")) is not int or task["schemaVersion"] != 1:
        raise ValueError(f"{key}: 未対応のタスク形式です")
    if task.get("id") != key or task.get("type") not in TYPES:
        raise ValueError(f"{key}: IDまたは種別が不正です")
    for name in ("title", "branch", "baseBranch"):
        if not isinstance(task.get(name), str) or not task[name].strip():
            raise ValueError(f"{key}: {name}が必要です")
    if "description" in task and not isinstance(task["description"], str):
        raise ValueError(f"{key}: descriptionは文字列で指定してください")
    commit = task.get("baseCommit", "")
    if commit is not None and (not isinstance(commit, str) or
                               not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", commit)):
        raise ValueError(f"{key}: baseCommitが不正です")
    for name in ("createdAt", "completedAt"):
        value = task.get(name, "")
        if name == "completedAt" and value is None:
            continue
        if not isinstance(value, str) or datetime.fromisoformat(value).tzinfo is None:
            raise ValueError(f"{key}: {name}にはタイムゾーン付きの日時が必要です")


def read_task(directory, key):
    """指定したタスクの実ファイルだけを読み込む。"""
    if not re.fullmatch(IDENTIFIER, key):
        raise ValueError("タスクIDの形式が不正です")
    path = directory / key / "task.json"
    if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
        raise ValueError(f"{key}: task.jsonを確認できません")
    task = json.loads(path.read_text(encoding="utf-8"))
    validate(task, key)
    return task


def save(directory, task):
    """同じディレクトリで書き終えたファイルを一括で置換する。"""
    folder = directory / task["id"]
    out = tempfile.NamedTemporaryFile(dir=folder, encoding="utf-8", mode="w", delete=False)
    tmp = Path(out.name)
    try:
        with out:
            json.dump(task, out, ensure_ascii=False, indent=2)
            out.write("\n")
        tmp.replace(folder / "task.json")
    finally:
        tmp.unlink(missing_ok=True)


def ensure_ignored(root):
    """既存の除外設定を保ち、タスクがGitの変更に混ざるのを防ぐ。"""
    if git("-C", root, "ls-files", "--", DIRECTORY):
        raise ValueError("_docs/tasks にGit追跡中のファイルがあります")
    status = subprocess.run(["git", "-C", root, "check-ignore", "-q", "--", DIRECTORY]).returncode
    if status == 0:
        return
    if status != 1:
        raise ValueError("Gitの除外設定を取得できません")
    ignore = root / DIRECTORY / ".gitignore"
    if not ignore.exists() and not ignore.is_symlink():
        with ignore.open("x", encoding="utf-8") as stream:
            stream.write("/.gitignore\n/????????-??????-*/\n")


def check_ignored(root, key):
    """保存前にメイン側の実際の除外判定を確認する。"""
    if subprocess.run(["git", "-C", root, "check-ignore", "-q", "--",
                       DIRECTORY / key / "task.json"]).returncode:
        raise ValueError("_docs/tasks のGit除外設定を確認してください")


def create(root, args):
    """事前整形後のHEADを固定し、既存のディレクトリを再利用せず採番する。"""
    if not re.fullmatch(SLUG, args.slug):
        raise ValueError("slugには英小文字・数字をハイフン区切りで指定してください")
    branch = git("branch", "--show-current")
    if not branch:
        raise ValueError("作業ブランチが必要です")
    if args.type == "task" and args.base_branch not in (None, branch):
        raise ValueError("taskの基準ブランチは現在の作業ブランチです")
    if args.type != "task" and not args.base_branch:
        raise ValueError("featureとreleaseには--base-branchが必要です")
    base = branch if args.base_branch is None else args.base_branch
    if base != branch:
        git("check-ref-format", "--branch", base)
        git("rev-parse", "--verify", "--end-of-options", f"refs/heads/{base}^{{commit}}")
    head = git("rev-parse", "--revs-only", "HEAD") or None
    now = datetime.now().astimezone()
    prefix = f"{now:%Y%m%d-%H%M%S}-{args.slug}"
    task = dict(schemaVersion=1, id=prefix, type=args.type, title=args.title, branch=branch,
                baseBranch=base, baseCommit=head, createdAt=now.isoformat(), completedAt=None)
    if args.description is not None:
        task["description"] = args.description
    validate(task, prefix)
    directory = root / DIRECTORY
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    ensure_ignored(root)
    for number in count(1):
        key = prefix if number == 1 else f"{prefix}-{number}"
        check_ignored(root, key)
        try:
            (directory / key).mkdir(mode=0o700)
        except FileExistsError:
            continue
        task["id"] = key
        save(directory, task)
        return task


def execute(root, args):
    """同じロックの中で読み取りと更新を行い、並行した部分更新を保護する。"""
    directory = root / DIRECTORY
    if directory.resolve() != directory:
        raise ValueError("タスク保存先にシンボリックリンクがあります")
    if args.command == "create":
        return create(root, args)
    if args.command == "list":
        if directory.exists() and not directory.is_dir():
            raise ValueError("_docs/tasks がディレクトリではありません")
        rows = []
        for path in sorted(directory.glob("*/task.json"), reverse=True):
            task = read_task(directory, path.parent.name)
            if args.branch and task["branch"] != args.branch:
                continue
            if args.type and task["type"] != args.type:
                continue
            if not args.active or task["completedAt"] is None:
                rows.append(task)
        return rows

    task = read_task(directory, args.id)
    if args.command == "get":
        return task
    updated = task.copy()
    if args.command == "update":
        fields = {k: v for k, v in vars(args).items() if k in ("title", "description") and v is not None}
        if not fields:
            raise ValueError("タイトルか説明を指定してください")
        updated.update(fields)
    elif args.command == "complete" and task["completedAt"] is None:
        updated["completedAt"] = datetime.now().astimezone().isoformat()
    elif args.command == "reopen":
        updated["completedAt"] = None
    if task != updated:
        validate(updated, args.id)
        ensure_ignored(root)
        check_ignored(root, args.id)
        save(directory, updated)
    return updated


def run(args):
    """全Worktreeで共通のディレクトリをロックし、参照操作ではファイルを作らない。"""
    root = main_worktree()
    if args.command == "root":
        return {"root": str(root)}
    fd = os.open(root, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_SH if args.command in ("get", "list") else fcntl.LOCK_EX)
        return execute(root, args)
    finally:
        os.close(fd)


def main():
    """成功は標準出力、操作エラーは標準エラーにJSONで返す。"""
    try:
        print(json.dumps(run(parse_args()), ensure_ascii=False))
        return 0
    except (ValueError, OSError) as exc:
        print(json.dumps({"errors": [{"reason": str(exc)}]}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
