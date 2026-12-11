## Git

- pushとPR作成はユーザーが行う。Claudeは実行しない
- それ以外の操作（add・commit・branch・merge・rebase・stash等）はClaudeが行ってよい
- commitはユーザーに頼まれたとき、または`agent-flow`スキルで承認されたプランを実行するときだけ行う
- 作業内容を失う操作は実行前に確認する
  - `reset --hard`、`restore`/`checkout -- <path>`、`clean`、`branch -D`、`stash drop`
- push済みのコミットは書き換えない（amendやrebaseで変えるとforce pushが必要になるため）
- 既定ブランチへのマージはユーザーが行う
- 既定ブランチへ直接commitするかはプロジェクトの`CLAUDE.md`に従う。指定がなければ確認する

## コミットメッセージ

プロジェクトに規約があればそれに従う。無ければ次の形にする。

- 件名1行だけで書く。本文とCo-Authored-By行は付けない
- Conventional Commits: `type: 説明`。typeは英語、説明は日本語
- type: feat/fix/refactor/perf/test/docs/build/chore
- 破壊的変更は`type!:`（例: `refactor!: CLI引数整理`）
- 件名は「何をしたか」を簡潔に
