---
name: review-staged
description: stagedの変更をレビューする。コミット直前のチェックと、taskのレビューで使う。ルール準拠・設計・スコープ逸脱に集中し、網羅的なバグ探しはビルトインcode-reviewに委ねる
allowed-tools: Bash(git *), Read, Grep, Glob
---

stagedの内容が、読み込まれているルールと既存の設計に沿っているかをレビューする。
stagedには自分の作業だけでなく、ブランチをsquashした大きな差分が載ることもある。規模を見てから読み方を決める。

## 基準

最初に`~/.claude/skills/review-branch/criteria.md`を読み、その観点と出力フォーマットに従う。

## 差分の取得

まず規模だけを見る。

- !`git status --short`
- !`git diff --cached --stat`

stagedが空なら「stagedなし」と伝えて終了する。unstagedは対象にしない。

規模に応じて読み方を変える。差分全体を無条件に読み込まない。

- 小さければ`git diff --cached`をまとめて読む
- 大きければ`git diff --cached --name-only`で一覧を取り、`git diff --cached -- <path>`でファイル単位に読む

## 固有の観点: スコープ

criteria.mdの観点に加えて次を見る。

- 変更が目的の範囲に収まっているか（無関係なリファクタ・自動生成物が混ざっていないか）
- squash由来で複数の目的が混ざっている場合は、分割を提案する
