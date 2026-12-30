#!/bin/bash
set -euo pipefail

# 復旧操作は行わず、呼び出し元に停止理由を伝える
stop_stash() {
    printf 'error=%s\n' "$1" >&2
    exit 1
}

[[ $# -ge 3 && -n $1 && -n $2 ]] || stop_stash '呼び出し元、要約、--all または -- ファイル... を指定してください'
message="$1: $2"
shift 2
case $1 in
    --all) [[ $# == 1 ]] || stop_stash '--all とファイル指定は併用できません' ;;
    --) [[ $# -gt 1 ]] || stop_stash '退避対象がありません' ;;
    *) stop_stash '退避範囲を明示してください' ;;
esac
mode=$1
shift

# 作業対象と進行中のGit操作を確認する
root=$(git rev-parse --show-toplevel)
cd "$root"
for marker in MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD rebase-apply rebase-merge sequencer; do
    path=$(git rev-parse --git-path "$marker")
    [[ ! -e $path ]] || stop_stash "Git操作が進行中です ($marker)"
done
unmerged=$(git ls-files -u)
[[ -z $unmerged ]] || stop_stash '未解決の競合があります'
branch=$(git symbolic-ref --short -q HEAD || printf 'DETACHED')
head=$(git rev-parse --verify -q HEAD || :)
printf 'root=%q\nbranch=%q\nhead=%s\n' "$root" "$branch" "$head"

# ファイル名に空白や改行があっても分割しない
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git status --porcelain=v1 --no-renames -uall -z > "$tmp/before"
if [[ ! -s $tmp/before && $mode == --all ]]; then
    echo 'status=clean'
    exit 0
fi
[[ -n $head ]] || stop_stash '初回コミット前の変更は退避できません'

# ディレクトリやパターンによる意図しない対象の拡大を防ぐ
: > "$tmp/keep"
selected=0
while IFS= read -r -d '' entry; do
    file=${entry:3}
    [[ ! -d $file || -L $file ]] || stop_stash "ディレクトリまたはサブモジュールを確認してください: $file"
    if [[ $mode != --all ]]; then
        match=no
        for requested in "$@"; do
            if [[ $file == "$requested" ]]; then match=yes; break; fi
        done
        if [[ $match == no ]]; then
            printf '%s\0' "$entry" >> "$tmp/keep"
            continue
        fi
    fi
    selected=$((selected + 1))
    case $file in
        *[[:cntrl:]]*) printf 'target=%q\n' "$file" ;;
        *) printf 'target=%s\n' "$file" ;;
    esac
done < "$tmp/before"
[[ $mode == --all || $selected == $# ]] || stop_stash '対象は変更のあるファイルを重複なくリポジトリ相対で指定してください'

# Gitはパス指定時もステージ全体をstashに記録する。
# 対象外の変更がある場合だけ、指定分を含む一時インデックスで退避する。
previous=$(git rev-parse --verify -q refs/stash || :)
if [[ -s $tmp/keep ]]; then
    # ステージ済みの削除はGitがstash作成後のパス処理で失敗するため、先に止める
    git --literal-pathspecs diff --cached --no-renames --diff-filter=D --quiet -- "$@" ||
        stop_stash 'ステージ済みの削除を含む部分退避はできません'
    git --literal-pathspecs ls-files --stage -z -- "$@" > "$tmp/entries"
    (
        export GIT_INDEX_FILE="$tmp/index"
        git read-tree HEAD
        git update-index --force-remove -- "$@"
        git update-index -z --index-info < "$tmp/entries"
        paths=()
        for file in "$@"; do paths+=(":(literal)$file"); done
        git stash push -q -u -m "$message" -- "${paths[@]}"
    )
else
    git stash push -q -u -m "$message"
fi

# stashの作成を確認してから、元のインデックスの対象分だけを戻す
hash=$(git rev-parse --verify refs/stash)
[[ $hash != "$previous" ]] || stop_stash '新しいstashを確認できません'
printf 'stash=%s\n' "$hash"
[[ $(git rev-parse "$hash^1") == "$head" && $(git rev-parse HEAD) == "$head" ]] ||
    stop_stash '退避中にHEADが変わりました'
if [[ -s $tmp/keep ]]; then
    git --literal-pathspecs diff --cached --quiet "$hash^2" -- "$@" ||
        stop_stash '退避したステージと元のインデックスが一致しません'
    # 未追跡ファイルも引数に含むため、パス指定のresetでステージだけを更新する
    git --literal-pathspecs reset -q HEAD -- "$@"
fi
git status --porcelain=v1 --no-renames -uall -z > "$tmp/after"
cmp -s "$tmp/keep" "$tmp/after" || stop_stash '退避後の変更一覧が想定と異なります'
printf 'status=stashed\nrestore=git stash apply --index %s\n' "$hash"
