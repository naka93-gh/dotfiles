# タスクCLIと保存形式

macOSのPython 3.9以上の標準ライブラリとGitを使う。
以下の `$cli` はこのスキルの `scripts/task.py` の絶対パス。
成功時は標準出力にJSON、失敗時は標準エラーに `{"errors":[{"reason":"原因"}]}` と非ゼロの終了コードを返す。

```sh
python3 "$cli" root
python3 "$cli" create --type task --slug fix-input --title '入力判定を修正' --description '空白だけの入力を拒否'
python3 "$cli" create --type feature --base-branch main --slug search --title '検索機能を追加'
python3 "$cli" get "$id"
python3 "$cli" list --branch main --type task --active
python3 "$cli" update "$id" --title '入力判定を統一'
python3 "$cli" complete "$id"
python3 "$cli" reopen "$id"
```

- rootはメインWorktreeの絶対パスを `{"root":"..."}` で返す。listは配列、他はタスク1件を返す。
- listの条件はすべて任意で、併用時は全条件に一致するものを返す。activeは未完了のみ。
- createではtype、slug、titleが必須。slugは英小文字・数字をハイフンでつなぐ。
  featureとreleaseは分岐元・統合先のローカルブランチをbase-branchで指定する。
- updateはtitle、descriptionの片方または両方を受け付ける。空の説明は空文字で指定できる。
  完了後も更新可能。completeの再実行では最初の完了日時を維持する。reopenは日時をクリアする。

## task.json

| 項目 | 内容 |
|---|---|
| schemaVersion | 整数の1 |
| id | 作成時の現地時刻とslugを組み合わせた YYYYMMDD-HHMMSS-slug。衝突時は -2、-3 と採番 |
| type | task、feature、release |
| title | 空白だけの値を除く題名 |
| description | 任意の説明 |
| branch | 実行元の作業ブランチ。detached HEADでは作成不可 |
| baseBranch | 基準ブランチ。taskで省略した場合は作業ブランチ |
| baseCommit | 作成時の実行元HEADの完全なハッシュ。初回コミット前はnull |
| createdAt | タイムゾーン付きISO 8601日時 |
| completedAt | 未完了はnull、完了時はタイムゾーン付きISO 8601日時 |

保存先はメインWorktreeの `_docs/tasks/<id>/task.json`。Gitで未除外の場合はtasks内に
ローカルな.gitignoreを新規作成する。既存の除外設定は上書きしない。
全WorktreeのCLI間でロックを共有し、同一ディレクトリ内の一時ファイルから置換する。
履歴・進捗・削除は管理しない。
