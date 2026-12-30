# dotfiles

dotfiles管理リポジトリ。

## Managed Files

| ファイル               | 説明                             |
| ---------------------- | -------------------------------- |
| `codex/AGENTS.md`      | Codexの共通開発ルール            |
| `codex/rules/`         | 設計・テスト・Git・文書の詳細ルール |
| `codex/skills/`        | Codexの開発スキル |
| `git/ignore`           | git の global excludes           |
| `vscode/settings.json` | VSCode ユーザー設定              |
| `rex/init.lua`         | Rexのキー割り当て                |
| `rex/defaults.sh`      | Rexの見た目の設定（plist）       |
| `obsidian/`            | Obsidianの保管庫の設定（`~/Projects`を保管庫として開く） |

シンボリックリンクの対応:

| リンク元（リポジトリ） | リンク先                                                         |
| ---------------------- | ---------------------------------------------------------------- |
| `codex/AGENTS.md`      | `~/.codex/AGENTS.md`                                              |
| `codex/rules/`         | `~/.codex/rules` |
| `codex/skills/<name>/` | `~/.agents/skills/<name>` |
| `git/ignore`           | `~/.config/git/ignore`                                           |
| `rex/init.lua`         | `~/.config/rex/init.lua`                                         |
| `obsidian/`            | `~/Projects/.obsidian`                                           |

`vscode/settings.json` はパスが OS 依存のため symlink せず手動配置する。

## セットアップ

- **Git** … 下記のsymlinkを張る。`core.excludesfile`を設定していなければ、gitは`~/.config/git/ignore`を読む
- **VSCode** … `vscode/settings.json` を `~/Library/Application Support/Code/User/settings.json` へ手動でコピーする
- **Rex** … 下記のsymlinkに加えて`sh rex/defaults.sh`を実行する
- **Obsidian** … 下記のsymlinkを張り、Obsidianで`~/Projects`を保管庫として開く
  - 各リポジトリの`_docs/`をまとめて読むため、保管庫は1つにしている
  - `workspace*.json`は開くたびに書き換わるため、`.gitignore`で管理から外している

```sh
DOTFILES="$HOME/Projects/personal/dotfiles"

mkdir -p "$HOME/.config/git"
ln -sf "$DOTFILES/git/ignore" "$HOME/.config/git/ignore"

mkdir -p "$HOME/.config/rex"
ln -sf "$DOTFILES/rex/init.lua" "$HOME/.config/rex/init.lua"

ln -sfn "$DOTFILES/obsidian" "$HOME/Projects/.obsidian"
```

### Codex

Git、Python 3.9以上、macOS標準のBashを使用する。dotfilesのルートから実行する。

```sh
cd "$HOME/Projects/personal/dotfiles"
/bin/bash codex/install.sh
```

共通ルール、詳細ルールと各スキルを個別にリンクする。既に同じ場所を指すリンクは維持し、
同名のファイルや異なるリンクがあれば作成前に停止する。既存のCodex設定や標準スキルは変更しない。
スキルを追加したら再実行する。削除・改名した場合は旧リンクの参照先を確認して個別に外す。

新しいCodexセッションで開発フローを使う。通常の相談では実装を開始しない。

| 呼び出し | 用途 |
|---|---|
| `$start-task` | 明示的な実装依頼。現在のブランチでステージングとコミット案の提示まで行う |
| `$start-feature` | 専用ブランチで計画承認後に実装・コミットし、結果承認を待つ |
| `$start-release` | 複数機能の要件を先に固め、承認した範囲内で統合ブランチへ順にマージする |

補助スキルは `stash-changes`、`run-checks`、`draft-commit`、`review`、`review-findings`、
`task-context`、`write-doc`。タスク・レビューの保存先はメインWorktreeの `_docs/`。

## 前提

作業端末は個人・業務ともに Mac。Windows 向けの差分は管理しない。

`vscode/settings.json` は `editor.fontFamily` に Operator Mono を指定しているため、未インストールの端末ではフォント指定のみ効かない。

### 必須拡張機能

- `Catppuccin.catppuccin-vsc` — カラーテーマ
- `Catppuccin.catppuccin-vsc-icons` — アイコンテーマ
- `esbenp.prettier-vscode` — フォーマッター
- `dbaeumer.vscode-eslint` — ESLint
