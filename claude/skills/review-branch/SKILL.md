---
name: review-branch
description: ブランチ全体（baseとの差分）をレビューする。PRを出す前のチェックと、agent-flowのレビューで使う。ルール準拠・設計・スコープ逸脱に集中し、網羅的なバグ探しはビルトインcode-reviewに委ねる
argument-hint: [base-branch]
allowed-tools: Bash(git *), Read, Grep, Glob
---

ブランチが最終的に持ち込む変更を、読み込まれているルールと既存の設計に照らしてレビューする。
コミット単位ではなく、baseとの差分全体を見る。

## 基準

最初に[criteria.md](criteria.md)を読み、その観点と出力フォーマットに従う。

## baseの決定

引数`$ARGUMENTS`があれば、それをbaseにする。無ければ次で判定する。

- !`git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null || echo "(origin/HEAD 未設定)"`
- !`git branch --format='%(refname:short)'`
- !`git rev-parse --abbrev-ref HEAD`

`origin/HEAD`が取れればそれを使う。取れない場合はブランチ一覧から既定ブランチを推定し、**どれをbaseにしたかを出力の冒頭に明記する**。
`main`と決め打ちしない。判断できなければユーザーに尋ねて止まる。

現在のブランチがbase自身なら、その旨を伝えて終了する。

## 差分の取得

baseを決めてから規模を見る。

```
git diff --stat <base>...HEAD
git log --oneline <base>..HEAD
```

差分が無ければ「baseとの差分なし」と伝えて終了する。

規模に応じて読み方を変える。差分全体を無条件に読み込まない。

- 小さければ`git diff <base>...HEAD`をまとめて読む
- 大きければ`git diff --name-only <base>...HEAD`で一覧を取り、`git diff <base>...HEAD -- <path>`でファイル単位に読む

## 固有の観点: ブランチとしての妥当性

criteria.mdの観点に加えて次を見る。

- 1つのブランチに複数の目的が混ざっていないか。混ざっていれば分割を提案する
- 途中で入れて後から不要になった変更、デバッグ用のコードやコメントアウトが残っていないか
- 一時ファイル・自動生成物・ロックファイルの意図しない混入がないか

## 出力

criteria.mdの出力フォーマットの前に、baseとコミット数を1行で書く。

```
base: <baseブランチ>（<N> commits / <M> files）
```
