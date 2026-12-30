#!/usr/bin/env python3
"""検証コマンドを1回実行し、結果ファイルのパスを出力する。"""

import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# MEMO: 検証時間の大半は外部コマンドが占める想定で、ビルド不要のPythonを採用。
# 起動時間や実行環境の準備が課題になった場合は、計測の上でバイナリ化を検討する。


def parse_args():
    """モード、検証名、コマンドの境界を検証する。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path, help="タスク用に作成済みの一時ディレクトリ")
    parser.add_argument("mode", choices=("before", "after", "full"))
    parser.add_argument("name", help="検証名（例 test、lint、build）")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="-- コマンド [引数...]")
    args = parser.parse_args()
    if not args.session.is_dir():
        parser.error("一時ディレクトリが存在しません")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", args.name):
        parser.error("検証名には英数字とハイフン、ピリオド、アンダースコアを使用してください")
    if sys.argv[4:5] != ["--"] or not args.command or not args.command[0]:
        parser.error("検証名の後に -- と実行コマンドを指定してください")
    return args


def allocate_directory(session, mode, name):
    """同一モードの過去の結果を残し、実行ごとに新しい保存先を確保する。"""
    parent = session.resolve() / mode
    parent.mkdir(mode=0o700, exist_ok=True)
    numbers = (p.name.split("-", 1)[0] for p in parent.iterdir())
    number = max((int(n) for n in numbers if n.isdecimal()), default=0) + 1
    while True:
        folder = parent / f"{number:03}-{name}"
        try:
            folder.mkdir(mode=0o700)
            return folder
        except FileExistsError:
            number += 1


def run_check(args, folder):
    """標準出力と標準エラーを直接ファイルに流し、終了理由と所要時間を記録する。"""
    result = {
        "mode": args.mode,
        "name": args.name,
        "command": args.command,
        "cwd": str(Path.cwd()),
        "exit_code": None,
    }
    # ログのサイズや文字コードに依存せず、シェルによる引数の再解釈も避ける。
    with (folder / "stdout.log").open("wb") as out, (folder / "stderr.log").open("wb") as err:
        result["started_at"] = datetime.now(timezone.utc).isoformat()
        start = time.monotonic()
        try:
            status = subprocess.run(args.command, stdout=out, stderr=err).returncode
        except OSError as error:
            result["launch_error"] = str(error)
            err.write(f"{error}\n".encode("utf-8"))
            status = 127 if isinstance(error, FileNotFoundError) else 126
        except KeyboardInterrupt:
            result["interrupted"] = True
            status = 130
        else:
            if status < 0:
                result["signal"] = -status
                status = 128 - status
            else:
                result["exit_code"] = status
        result["duration_seconds"] = time.monotonic() - start

    # 終了コードだけでは品質を判断できないため、評価はスキル側で行う。
    path = folder / "result.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(path)
    return status


def main():
    """記録に失敗した場合は検証結果の代わりにエラーを通知する。"""
    args = parse_args()
    try:
        folder = allocate_directory(args.session, args.mode, args.name)
        return run_check(args, folder)
    except OSError as error:
        print(f"検証結果を保存できませんでした: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
