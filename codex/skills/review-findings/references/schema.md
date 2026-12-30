# 指摘管理CLIの入出力

Python 3.9以上の標準ライブラリとGitを使用する。以下では `$cli` をこのスキルの
`scripts/findings.py` の絶対パスとする。コマンドの実行場所は対象リポジトリ内。
成功時は終了コード0と標準出力のJSON、失敗時は非ゼロと標準エラーのJSONを返す。

## 共通仕様

- `create-review`、`add`、`update` は `--request-id UUID` が必須。
  例として `python3 -c 'import uuid; print(uuid.uuid4())'` で発行できる。
- 同じUUID・操作・入力なら初回成功時の応答を返す。最新の状態はgetで確認する。
  入力ハッシュはキー順を統一したJSONのSHA-256。配列の順序は区別する。
  addではファイル名ではなく読み込んだJSONを比較する。
- 要求IDの照合、データ更新、成功応答の記録は同じトランザクションで行う。
  入力エラーや制約違反では全件ロールバックする。失敗した要求は保存しない。
- 日時はUTCのISO 8601、文字コードはUTF-8。レビューIDは正の整数、指摘IDは
  `R-000001` 形式。SQLiteがプロジェクト内で連番を発行する。外部から採番しない。
- エラー例は `{"errors":[{"index":1,"field":"severity","reason":"未定義の重要度"}]}`。
  入力項目のエラーは可能な限りまとめる。indexは0始まり。操作全体のエラーはreasonのみ。

## create-review

```sh
python3 "$cli" create-review --task '集計処理' --target staged --request-id "$create_id"
```

| --target | 対象 | 追加引数 |
|---|---|---|
| staged | インデックスとHEADの差分 | なし |
| unstaged | インデックスと作業ツリーの差分、未追跡ファイル | なし |
| all | HEADと作業ツリーの差分、未追跡ファイル | なし |
| branch | 指定した比較元との共通祖先からHEADまで | --base main |
| commit | 指定コミットと第1親との差分。初回は空ツリーから | --commit コミットID |

start-*から呼ぶときは `--task` にtask.jsonのidを渡す。start-featureのステップでは
`--target staged --step-id STEP-001` のようにPlanの識別子を指定する。
--step-idはstaged限定の任意項目。ブランチ全体は `--target branch --base "$base_commit"` とし、
整形後の基準コミットを使う。開始時のブランチ名が移動しても基準を変えない。

任意の `--path` で対象をGitルート相対のパスに限定できる。
戻り値はid、task_name、branch、target_type、base_commit、head_commit、diff_hash、created_at、step_id（未指定時はnull）。
branchは実行中のブランチ（detached HEADならnull）。commitではhead_commitに対象コミットを記録する。
比較元がなければbase_commitはnull。差分と必要な未追跡ファイルの識別情報からSHA-256を求め、
差分本体は保存しない。ハッシュから当時のコードは復元できない。

## add

```sh
python3 "$cli" add --review 1 --request-id "$add_id" --file findings.json
```

--file省略時は標準入力から同じ形式のJSON配列を読む。空配列は不可。

```json
[
  {
    "severity": "High",
    "title": "空配列の合計が1になる",
    "file_path": "src/total.py",
    "line": 14,
    "issue": "合計の初期値が1",
    "impact": "すべての合計が1多くなる",
    "reason": "仕様上の初期値は0",
    "suggestion": "初期値を0に変更する",
    "round": 1,
    "reviewer": "A"
  }
]
```

| 項目 | 条件 |
|---|---|
| severity | 必須。Critical、High、Medium、Low、Info |
| title | 必須。指摘内容が伝わる見出し |
| file_path、line | 場所を特定できる場合に記載。行番号は1以上、指定時はパス必須 |
| issue、impact、reason、suggestion | Critical・High・Mediumはすべて必須。確度は説明に含める |
| round | 初めて指摘した回。1〜3、省略時は1 |
| reviewer | レビュアーの識別名 |
| recurrence_of | 別レビューにあるresolvedの指摘ID。再発時のみ指定 |

成功例は `{"ids":["R-000001"]}`。初期状態はopen。登録後の重要度、説明、対象箇所は変更不可。

## update

```sh
python3 "$cli" update R-000001 --status fixed --reason '初期値を0に修正' --request-id "$update_id"
```

状態と理由が必須。対応コミットがあれば `--commit` で指定する。
duplicateへの変更時のみ `--duplicate-of R-000002` が必須。自身や重複済みの指摘は参照できない。
更新後の指摘を返す。状態と履歴は同時に更新する。

| 現在 | 遷移先 |
|---|---|
| open | fixed、resolved、rejected、deferred、duplicate |
| fixed | resolved、open |
| deferred、rejected | open |
| resolved、duplicate | なし |

openから直接resolvedにするのは再レビュー不要で確認済みの場合に限る。

## 参照操作

```sh
python3 "$cli" get R-000001
python3 "$cli" list --status open --severity High --limit 20
python3 "$cli" history R-000001
python3 "$cli" summary --review 1
python3 "$cli" reviews --task "$task_id"
python3 "$cli" list --task "$task_id" --step-id STEP-001
python3 "$cli" summary --task "$task_id"
```

- getは指摘1件、listはID昇順の配列を返す。
- historyは状態変更の履歴を登録順で返す。初回登録は含めない。
- reviewsは必須の `--task` と任意の `--step-id` に一致するレビューをID昇順で返す。
  指摘の有無を問わずcreate-reviewと同じ列を返す。DBがなければ空配列。
- listとsummaryは `--task`、`--step-id`、`--review`、`--branch`、`--file`、`--status`、`--severity` の完全一致条件をANDで組み合わせる。
  `--limit` はlistのみ。summaryはtotal、by_severity、by_statusを返す。重複を含む全登録件数を集計する。
- DBがなければlistとsummaryは空の結果を返す。getとhistoryはエラー。参照操作でDBは作成しない。

## 保存仕様

メインWorktreeの `_docs/reviews/findings.sqlite3` を初回のcreate-reviewで初期化する。
指摘IDと要求IDは全Worktreeで共有する。旧Worktreeの個別DBは自動移行しない。
メインWorktree側で追跡状態と除外設定を確認する。Gitの除外設定がなければ保存先にDBと補助ファイル用のローカルな.gitignoreを作る。
既存の除外ファイルは上書きしない。既に追跡中のDBや除外できないDBへの書き込みは停止する。
スキーマは [schema.sql](../scripts/schema.sql) に定義する。user_versionは2。
v1の参照では既存レビューのstep_idをnullとして扱い、DBは変更しない。最初の書き込みと同じ
トランザクションで列を追加し、失敗時は版も含めて元に戻す。保存済みの旧要求を同じUUIDで
再送すると、step_idを含まない当時の応答が返る。未知のバージョンでは停止する。
