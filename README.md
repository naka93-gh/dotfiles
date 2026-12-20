# dotfiles

dotfiles管理リポジトリ。

## Managed Files

| ファイル               | 説明                             |
| ---------------------- | -------------------------------- |
| `git/ignore`           | git の global excludes           |
| `vscode/settings.json` | VSCode ユーザー設定              |
| `rex/init.lua`         | Rexのキー割り当て                |
| `rex/defaults.sh`      | Rexの見た目の設定（plist）       |
| `obsidian/`            | Obsidianの保管庫の設定（`~/Projects`を保管庫として開く） |

シンボリックリンクの対応:

| リンク元（リポジトリ） | リンク先                                                         |
| ---------------------- | ---------------------------------------------------------------- |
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

## 前提

作業端末は個人・業務ともに Mac。Windows 向けの差分は管理しない。

`vscode/settings.json` は `editor.fontFamily` に Operator Mono を指定しているため、未インストールの端末ではフォント指定のみ効かない。

### 必須拡張機能

- `Catppuccin.catppuccin-vsc` — カラーテーマ
- `Catppuccin.catppuccin-vsc-icons` — アイコンテーマ
- `esbenp.prettier-vscode` — フォーマッター
- `dbaeumer.vscode-eslint` — ESLint
