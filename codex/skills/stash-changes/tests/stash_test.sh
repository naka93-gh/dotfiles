#!/bin/bash
set -euo pipefail

script=$(cd "$(dirname "$0")/../scripts" && pwd)/stash.sh
# 呼び出し元のGit設定やリポジトリをテストに持ち込まない
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
git init -q
git config user.name Tester
git config user.email test@example.invalid
printf 'base\n' > a
cp a b
echo ignored > .gitignore
git add a b .gitignore
git commit -qm init

# テスト用の依頼名で退避する
stash_changes() {
    /bin/bash "$script" start-task '動作確認' "$@"
}

# 失敗時に対象が残り、stashが増えていないことを確認する
expect_stop() {
    local before
    before=$(git rev-parse -q --verify refs/stash || :)
    if stash_changes "$@" > "$tmp/.git/stop.log" 2>&1; then
        echo "停止しなかった: $*" >&2
        exit 1
    fi
    grep -q "^error=" "$tmp/.git/stop.log"
    [[ $(git rev-parse -q --verify refs/stash || :) == "$before" ]]
}

# 作業ツリーとステージの差分を比較できる形にする
snapshot() {
    git status --porcelain -uall
    git diff --cached --binary
    git diff --binary
}

# 退避した変更を復元し、元の状態と比較する
round_trip() {
    local before result hash
    before=$(snapshot)
    result=$(stash_changes "$@")
    hash=$(git rev-parse refs/stash)
    [[ $result == *"stash=$hash"* ]]
    [[ -z $(git status --porcelain -uall) ]]
    git stash apply --index -q "$hash"
    [[ $(snapshot) == "$before" ]]
    [[ $(git rev-parse refs/stash) == "$hash" ]]
}

# 変更なし・無視対象のみ・引数なし
result=$(stash_changes --all)
[[ $result == *'status=clean'* ]]
echo keep > ignored
[[ $(stash_changes --all) == *'status=clean'* && $(cat ignored) == keep ]]
expect_stop
echo 'OK 変更なし・無視対象・引数の検証'

# 変更状態ごとの復元
echo staged > a
git add a
round_trip --all
first=$(git rev-parse refs/stash)
git restore --staged -- a
round_trip --all
git restore -- a
echo new > '日本 語'
round_trip -- '日本 語'
[[ $(cat '日本 語') == new ]]
echo 'OK ステージ済み・未ステージ・未追跡・空白と日本語'

# 混在した変更と既存のstash
echo staged > a
git add a
echo work > a
echo other > b
round_trip --all
[[ $(git stash list --format=%H | tail -1) == "$first" ]]
echo 'OK 混在・既存stashの保持'

# 対象外のステージ済み変更がstashにも混入しないこと
git add b
echo unstaged >> b
git show :b > ignored
stash_changes -- a '日本 語'
hash=$(git rev-parse refs/stash)
git diff --quiet HEAD "$hash" -- b
git diff --quiet HEAD "$hash^2" -- b
git show :b | cmp - ignored
[[ $(cat b) == $'other\nunstaged' && ! -e '日本 語' ]]
git diff --quiet HEAD -- a
# 引き継いだ作業が完了し、作業ツリーが空になった状態で復元する
git add b
git commit -qm '引き継いだ作業'
git stash apply -q --index "$hash"
[[ $(git show :a) == staged && $(cat a) == work && $(cat '日本 語') == new ]]
[[ $(cat b) == $'other\nunstaged' ]]
git diff --quiet HEAD -- b
before=$(snapshot)
echo 'OK 部分退避とインデックスの復元'

# パス指定は完全一致のみ
expect_stop -- .
expect_stop -- missing
expect_stop -- ignored
echo star > '*'
echo hyphen > ./-x
stash_changes -- '*' -x
[[ ! -e '*' && ! -e ./-x && $(snapshot) == "$before" ]]
echo 'OK 特殊文字・対象外パス'

# Git操作の途中では作業を始めない
for marker in MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD rebase-apply rebase-merge; do
    touch ".git/$marker"
    expect_stop --all
    rm ".git/$marker"
    [[ $(snapshot) == "$before" ]]
done
echo 'OK 進行中のGit操作'

# ステージ済み削除の部分退避はstash作成前に止める
git rm -q b
before=$(snapshot)
expect_stop -- b
[[ $(snapshot) == "$before" ]]
round_trip --all
echo 'OK 削除の部分退避は停止・全体退避は復元可能'

# 競合状態を作り、変更が保持されることを確認する
blob=$(git rev-parse HEAD:a)
printf '0 %s\ta\n100644 %s 2\ta\n100644 %s 3\ta\n' "$blob" "$blob" "$blob" | git update-index --index-info
[[ -n $(git ls-files -u) ]]
expect_stop --all
[[ -n $(git ls-files -u) ]]
echo 'OK 未解決の競合'
