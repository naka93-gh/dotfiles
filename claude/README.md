# Claude Code設定

Claude Code（`~/.claude`）向けの設定・ルール・スキルを管理する。

## 構成

| パス            | 説明                                                                                        |
| --------------- | ------------------------------------------------------------------------------------------- |
| `rules/`        | 全プロジェクトへ効かせるルール。1ファイル1トピック                                          |
| `skills/`       | 自作スキル（ワークフロー）                                                                  |
| `mods/`         | 自作mod（表示のカスタム）。`settings.json`の`env.CLAUDE_CODE_PLUGIN_DIRS`で読み込む         |
| `settings.json` | Claude Codeのグローバル設定（permissions / model / language / plugins / env / tui / theme） |

共通ルールは`rules/`が持つ。プロジェクト固有のことは各リポジトリの`CLAUDE.md`に書く。
`claude/CLAUDE.md`はこのディレクトリで作業するときの案内で、`~/.claude/CLAUDE.md`へはリンクしない。
端末固有の値や機密は`~/.claude/settings.local.json`（gitignore対象・Claude Codeが別管理）へ置き、ここでは管理しない。

## rules/

`~/.claude/rules/*.md`はClaude Codeが起動時に自動で読み込む。`@`参照は不要。

| ファイル        | 適用            | 内容                                                           |
| --------------- | --------------- | -------------------------------------------------------------- |
| `writing.md`    | 常時            | 日本語テキストの表記・文章・応答の書き方                       |
| `workflow.md`   | 常時            | 作業の進め方・破壊的操作・確認の作法                           |
| `design.md`     | 常時            | 依存方向・ファイル配置・責務の分割・単純さと共通化・依存の追加 |
| `security.md`   | 常時            | 機密情報の扱い                                                 |
| `git.md`        | 常時            | Git操作の担当・コミットメッセージ                              |
| `comments.md`   | 常時            | コメント規約（言語非依存の部分）                               |
| `typescript.md` | `**/*.{ts,tsx}` | 型・JSDoc・テスト命名                                          |
| `rust.md`       | `**/*.rs`       | ツールチェイン・プロファイル・定番クレート                     |
| `swift.md`      | `**/*.swift`    | コメント（`///`と`//`の使い分け・なぜを書く場所）              |
| `sql.md`        | `**/*.sql`      | クエリの書き方                                                 |

`paths:` frontmatterを書いたものは、マッチするファイルを触ったときだけ読み込まれる。書かなければ常時読み込まれる。

### 書くときの基準

- **プロジェクト固有のことは書かない。** ファイル名・定数名・ディレクトリ構成が出てきたら、それは各リポジトリの`CLAUDE.md`の担当
- **コードを読めば分かることは書かない。** 落とし穴・理由・既定と異なる規約だけを残す
- 言語やファイル種別に依存するものは`paths:`で絞る。常時読み込まれる量を増やさない
- スキルにルール本文を写経しない。スキルは「どう点検し、どう直すか」だけを持ち、規約はここを正とする

### 追加のしかた

いきなりここへ置かず、**まず1つのプロジェクトの`.claude/rules/`で試す。**
運用して問題がなければファイル単位でここへ移し、プロジェクト側からは消す（両方に置かない）。

```sh
mv <project>/.claude/rules/<name>.md "$DOTFILES/claude/rules/<name>.md"
```

### 特定のルールを外したいとき

プロジェクトの`.claude/settings.json`に`claudeMdExcludes`を書く。絶対パスのglobで指定する。

```json
{ "claudeMdExcludes": ["/Users/naka/.claude/rules/**"] }
```

## skills/

実装はClaudeに任せ、ユーザーは指示・承認・レポートの確認を行う前提で組んでいる。

```
単発（ブランチを切らずに直す）:
  /task <指示> → 修正 → 検証 → stage → review-staged（別エージェント）→ チャットにサマリー
  → ユーザーがcommit

まとまった開発（ブランチで進める）:
  /agent-flow <指示> → 要件の確認 → plan.html → 承認 → ステップごとに実装とcommit
  → review-branch（別エージェント）→ report.html → 承認 → ユーザーがマージ
```

| スキル                 | 呼び出し         | 内容                                                                                           |
| ---------------------- | ---------------- | ---------------------------------------------------------------------------------------------- |
| `task`                 | ユーザーのみ     | 単発の作業を修正からレビューまで進め、チャットにサマリーとコミットメッセージ案を出す           |
| `agent-flow`           | ユーザーのみ     | プランとレポートを`_docs/reports/YYYY-MM-DD_<slug>/`にHTMLで出し、2か所で承認を取る            |
| `review-staged`        | ユーザー・Claude | stagedの差分をレビューする。`task`から呼ばれる                                                 |
| `review-branch`        | ユーザー・Claude | baseとの差分全体をレビューする。`agent-flow`から呼ばれる                                       |
| `commit-message`       | ユーザー・Claude | 差分からコミットメッセージ案を出す。commitはしない                                             |
| `format-check`         | ユーザーのみ     | コメントとテスト名の体裁を点検し、確実な違反だけ直す                                           |
| `comment-cleanup-diff` | ユーザーのみ     | 差分の中のコメントを、規約とAIっぽい表現の観点で書き直す                                       |
| `comment-cleanup`      | ユーザーのみ     | リポジトリ全体のコメントを同じ観点で書き直す                                                   |
| `doc-html`             | ユーザーのみ     | 閲覧用のHTML（レポート型・マトリクス型・設計書型）を作る。`agent-flow`もこのテンプレートを使う |
| `c4-snapshot`          | ユーザーのみ     | C4モデルの3段階の図と説明を`_docs/architecture/<タグまたはSHA>/`にMarkdownで出す               |

「ユーザーのみ」は`disable-model-invocation: true`を書いたスキルで、Claudeからは呼び出されない。

- レビューの観点は`review-branch/criteria.md`にまとめ、`review-staged`と`review-branch`が共通で使う
- コメント見直しの基準は`comment-cleanup/criteria.md`にまとめ、`comment-cleanup`と`comment-cleanup-diff`が共通で使う
- `skills/synced/`はスキルではない。`.gitignore`で管理対象から外している

## mods/

`settings.json`の`env.CLAUDE_CODE_PLUGIN_DIRS`に書いたディレクトリが読み込まれる。今は`~/.claude/mods/layout`だけを書いている。

| mod      | 内容                                                       |
| -------- | ---------------------------------------------------------- |
| `layout` | 会話・ツールの行・入力欄の周り・横のパネルの見た目を変える |

`layout`が変える場所:

| 場所 | 部品 | 変えること |
| --- | --- | --- |
| 会話 | `UserMessage` | 自分の投稿をカードにする |
| 会話 | `Placed` | 段階が変わった位置に「── レビュー ──」の区切り線を画面の幅いっぱいに入れる |
| 会話 | `ToolUse`・`ToolGroup` | ツールごとにアイコンと色を付ける。編集は差分の増減の行数、テストは結果のバッジも出す。`flow_progress`の行は出さない |
| 会話 | `CodeBlock` | 枠を付け、上に言語名を出す |
| 会話 | `ToolResult` | 編集の差分に枠を付け、上にファイル名を出す |
| 会話 | `TurnDuration` | ターンの時間・ツールの回数・コンテキストの増分・commit数を出す |
| 入力欄の周り | `AbovePrompt` | 進み具合・作業状態・使用状況の帯を出す |
| 入力欄の周り | `PromptHint` | 末尾にブランチ名と未commitのファイル数を足す |
| 横 | `Pane` | `/task`か`/agent-flow`を始めると開き、段階・レビューの指摘の件数・変更したファイルを出す |

入力欄の上の帯:

```
╭──────────────────────────────────────────────────────────────────────────────╮
│ task ・ レビュー 2回目                        ██████████████████░░░░░░ 3/4 │  ← /taskか/agent-flowの実行中だけ
│ ⠹ 作業中 1:24   ctx ▰▰▰▰▱▱▱▱▱▱ 42%   5h ▰▰▱▱▱▱▱▱▱▱ 23% ↻14:00   7d ▰▰▰▰▰▰▱▱▱▱ 61% ↻12/18 │
╰──────────────────────────────────────────────────────────────────────────────╯
```

- 進み具合の段階と、レビューの指摘の件数は、Claudeが`flow_progress`ツール（`mcp__layout__flow_progress`）で報告する
  - 報告するタイミングは`task`と`agent-flow`の`SKILL.md`に書いてある
  - 最初の段階だけは、スキルの起動で自動的に表示される
- コンテキストの使用率と利用上限は、ターンが終わるたびに更新される
  - ゲージは80%未満で緑、80%以上で黄、90%以上で赤になる
- 作業中はスピナーが回り、経過時間が表示される
  - フローの実行中はフローを始めてから、それ以外はターンを始めてからの時間

### テスト結果のバッジ

PJの`.claude/layout.json`に、Bashの出力から成功数と失敗数を読み取る正規表現を書く。件数は1つ目のキャプチャから読む。ファイルが無いPJではバッジを出さない。

```json
{
  "testResult": { "passed": "(\\d+) passed", "failed": "(\\d+) failed" }
}
```

テストのツールごとの出力の例（上の設定はVitest・Jest・cargo testで共通に使える）:

| ツール | 出力の例 |
| --- | --- |
| Vitest | `Tests  1 failed \| 41 passed (42)` |
| Jest | `Tests:       1 failed, 41 passed, 42 total` |
| cargo test | `test result: FAILED. 41 passed; 1 failed;` |
| XCTest | `Executed 42 tests, with 1 failure`（形が違うので、`passed`に`Executed (\\d+) tests`、`failed`に`with (\\d+) failure`を書く。成功数の代わりに全体の件数が出る） |

### ファイル構成

```
mods/layout/
├── .claude-plugin/
│   ├── plugin.json      modの名前と説明
│   └── types/           Claude Codeが生成する型定義。中の.gitignoreで管理対象から外している
├── hooks/
│   ├── hooks.json       読み込むモジュールの一覧
│   ├── register.tsx     各部品のフックを登録する。複数の部品が使うイベントもここで登録する
│   ├── flow.ts          flow_progressツール、フローの開始、区切り線の挿入
│   ├── usage.ts         コンテキスト・利用上限の計測、スピナー用の時刻
│   ├── git.ts           ブランチ名と変更の取得、ヒント行
│   ├── test-result.ts   .claude/layout.jsonの読み込み、テスト結果の解析
│   ├── turn.tsx         ターンの集計、ターンを閉じる行
│   ├── band.tsx         入力欄の上の帯
│   ├── transcript.tsx   投稿・返答・コードブロック・区切り線
│   ├── tools.tsx        ツールの行
│   ├── pane.tsx         横のパネル
│   ├── format.ts        表示用の文字列の変換
│   └── on.ts            フックを登録する関数の型
├── types/
│   └── index.d.ts       状態（$.state）の型定義
└── tsconfig.json        .claude-plugin/types/のtsconfig.jsonを継承する
```

modの制約:

- マッチャーの無いフックは、1つのイベントに1回しか登録できない
- 別ファイルの関数に`$`を渡すときは、アロー関数ではなく`function`宣言にする
- 状態を読み書きする`atom`は、使うファイルの中で定義する
- ツールの標準の行は先頭に1行の空きを持つ。横に並べるアイコンは1行下げる

## セットアップ

リポジトリのパスを`DOTFILES`に設定して以下を実行する。

```sh
DOTFILES="$HOME/Projects/personal/dotfiles"

mkdir -p "$HOME/.claude"
ln -sfn "$DOTFILES/claude/rules"        "$HOME/.claude/rules"
ln -sfn "$DOTFILES/claude/skills"       "$HOME/.claude/skills"
ln -sfn "$DOTFILES/claude/mods"         "$HOME/.claude/mods"
ln -sf  "$DOTFILES/claude/settings.json" "$HOME/.claude/settings.json"
```

> [!NOTE]
> ディレクトリには`-n`を付ける。`ln -sf`だけだと、既にディレクトリへのsymlinkがある場合にリンク先の**中**へ張られてしまう。
> `~/.claude/skills`や`~/.claude/rules`に既存のファイルがあるときは、先に`claude/`配下へ移してから貼り直す。

> [!NOTE]
> `settings.json`はClaude Code自身が書き換える（`/config`等）。書き込み方式によってはsymlinkが実体ファイルに戻りリンクが切れることがある。
> 設定変更後に管理対象から外れていたら、上の`ln`を再実行して貼り直す。

| リンク元（リポジトリ） | リンク先                  |
| ---------------------- | ------------------------- |
| `claude/rules`         | `~/.claude/rules`         |
| `claude/skills`        | `~/.claude/skills`        |
| `claude/mods`          | `~/.claude/mods`          |
| `claude/settings.json` | `~/.claude/settings.json` |

## 確認

セッションで`/context`を実行し、**Memory files**に`rules/`のファイルが出ているかを見る。`paths:`付きのルールは、対象のファイルを読むまで載らない。
