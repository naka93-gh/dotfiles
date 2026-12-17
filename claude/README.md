# Claude Code設定

Claude Code（`~/.claude`）のグローバル設定を管理する。

| パス            | 説明                                                                           |
| --------------- | ------------------------------------------------------------------------------ |
| `settings.json` | permissions / model / language / plugins / env / tui / theme                   |
| `mods/`         | 古い`layout`。以前から起動しているセッションが読んでいるため残している         |

ルール、スキル、プラグインは`claude-mods`リポジトリで管理する。
端末固有の値や機密は`~/.claude/settings.local.json`（gitignore対象・Claude Codeが別管理）へ置き、ここでは管理しない。

## セットアップ

```sh
DOTFILES="$HOME/Projects/personal/dotfiles"

mkdir -p "$HOME/.claude"
ln -sf "$DOTFILES/claude/settings.json" "$HOME/.claude/settings.json"
```

ルールとスキルのリンクは、`claude-mods`のREADMEに従って張る。

> [!NOTE]
> `settings.json`はClaude Code自身が書き換える（`/config`等）。書き込み方式によってはsymlinkが実体ファイルに戻りリンクが切れることがある。
> 設定変更後に管理対象から外れていたら、上の`ln`を再実行して貼り直す。
