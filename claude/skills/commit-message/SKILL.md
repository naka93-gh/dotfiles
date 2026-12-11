---
name: commit-message
description: 現在の変更（staged優先、なければunstaged）からコミットメッセージ案を提示する。Claudeはcommitを実行せず、案だけを出す
user-invocable: true
allowed-tools: Bash(git *), Read
---

## 差分の取得

まず規模だけを見る。

- !`git status --short`
- !`git diff --cached --stat`
- !`git diff --stat`

stagedがあればstagedだけを、無ければunstagedを対象にする。
どちらも空なら「コミット対象なし」と伝えて終了する。

規模に応じて読み方を変える。差分全体を無条件に読み込まない。

- 小さければ`git diff --cached`（unstagedなら`git diff`）をまとめて読む
- 大きければファイル単位で`git diff --cached -- <path>`を読む

## スタイルの把握

!`git log --oneline -20 2>/dev/null || echo "(コミット履歴なし)"`

読み込まれているルール（`git.md`、プロジェクトの`CLAUDE.md`と`.claude/rules/`）にコミット規約があれば、それに従う。
規約が無ければ、履歴からプレフィックス・言語・粒度を読み取って合わせる。

## メッセージの方針

- 件名は何をしたかを1行で
- 複数の論点が混ざっていれば分割を提案し、分け方も併記する

## 出力フォーマット

1〜3案を提示する。各案は次の形式:

```
### 案N

<件名>
```

末尾に「なぜこの粒度・プレフィックスを選んだか」を1行添える。

## 実行しない

このスキルは案を出すところまで。`git commit`は呼ばない。
