#!/bin/bash
# 共通ルールとスキルをユーザー単位でリンクする。macOS標準のBashで実行可能。
set -euo pipefail

source_dir=$(cd "$(dirname "$0")" && pwd -P)
codex_dir="$HOME/.codex"
skills_dir="$HOME/.agents/skills"
sources=("$source_dir/rules")
targets=("$codex_dir/rules")

# スキル単位で登録し、他の配布元のスキルを残す。
for file in "$source_dir"/skills/*/SKILL.md; do
    skill=${file%/SKILL.md}
    [[ -f "$file" ]] || { echo "スキルがありません: $source_dir/skills" >&2; exit 1; }
    sources+=("$skill")
    targets+=("$skills_dir/${skill##*/}")
done
# 共通ルールが参照するスキルを先に用意する。
sources+=("$source_dir/AGENTS.md")
targets+=("$codex_dir/AGENTS.md")

# 既存の設定を置き換えないよう、リンク作成前に全件を確認する。
for i in "${!targets[@]}"; do
    target=${targets[i]}
    source_path=${sources[i]}
    [[ -e "$source_path" ]] || { echo "リンク元がありません: $source_path" >&2; exit 1; }
    if [[ -e "$target" || -L "$target" ]]; then
        if [[ ! -L "$target" || ! "$target" -ef "$source_path" ]]; then
            echo "既存の設定と競合しています: $target" >&2
            exit 1
        fi
    fi
done

mkdir -p "$codex_dir" "$skills_dir"
for i in "${!targets[@]}"; do
    target=${targets[i]}
    if [[ ! -L "$target" ]]; then
        ln -s "${sources[i]}" "$target"
        echo "作成: $target"
    fi
done
