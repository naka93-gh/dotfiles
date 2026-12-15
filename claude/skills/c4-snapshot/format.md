# 出力の形式

## ファイル構成

```
_docs/architecture/<タグ名または短いSHA>/
├── README.md
├── 1_context.md
├── 2_containers.md
└── 3_components/
    └── <コンテナのalias>.md   コードを持つコンテナごとに1つ
```

## 共通の決まり

- 文章は日本語で書く。aliasと技術名は英語のままにする
- 根拠のパスはリポジトリのルートからの相対パスで、バッククォートで囲む
  - ディレクトリは末尾に`/`を付ける（例: `` `Utacho/Features/Search/` ``）
  - 型名で示したいときは、パスの後ろに括弧で添える（例: `` `Utacho/App/UtachoApp.swift`（`UtachoApp`） ``）
- 推測は書かない。確認できなかったことは「コードから確認できなかったこと」に回す
  - 無ければ「なし」と書き、節は消さない

## Mermaidの記法

公式ドキュメント（https://mermaid.js.org/syntax/c4.html）で対応済みのものだけを使う。

### 使う記法

| 種類 | 記法 |
| --- | --- |
| 図 | `C4Context`・`C4Container`・`C4Component` |
| 人 | `Person(alias, "名前", "説明")`・`Person_Ext` |
| システム | `System(alias, "名前", "説明")`・`System_Ext`・`SystemDb`・`SystemDb_Ext`・`SystemQueue`・`SystemQueue_Ext` |
| コンテナ | `Container(alias, "名前", "技術", "説明")`・`Container_Ext`・`ContainerDb`・`ContainerDb_Ext`・`ContainerQueue`・`ContainerQueue_Ext` |
| コンポーネント | `Component(alias, "名前", "技術", "説明")`・`Component_Ext`・`ComponentDb`・`ComponentQueue` |
| 境界 | `Enterprise_Boundary`・`System_Boundary`・`Container_Boundary`・`Boundary`（`{ }`で要素を囲む） |
| 関係 | `Rel(from, to, "何をするか", "技術")`・`BiRel` |
| 配置 | `UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")` |

### 使わない記法

公式ドキュメントで未対応、または対応予定なしとされている。

- `Legend`
- `AddElementTag`・`AddRelTag`・`$tags`・`$link`・sprite
- 線種の指定（`DashedLine`・`DottedLine`・`BoldLine`）・図形の指定（`RoundedBoxShape`・`EightSidedShape`）
- `Lay_U`・`Lay_D`・`Lay_L`・`Lay_R`

### 配置

自動レイアウトは無く、記述した順で位置が決まる。

- 外側から順に書く: 人 → 対象のシステム（境界） → 外部システム
- 境界の中も、呼び出す側を先、呼ばれる側を後に書く
- 1行に並ぶ数は`UpdateLayoutConfig`の`c4ShapeInRow`（既定4）で決まる。書くときは`title`の次の行に置く

### 図を分ける

1つの図の要素は10個前後、多くても12個までにする。境界は数えない。

- 超えるときは、同じファイルの中で図を分ける
  - 例: レイヤーの図と、機能の図
  - 1つ目の図では、まとめたディレクトリを1つのコンポーネントにし、2つ目の図でその中を描く
  - 図ごとに`###`の見出しを付け、要素と関係の表も図ごとに分ける
- 関係の線は主な依存だけを描く。確認できた関係はすべて関係の表に書く
  - 多くの要素から共通のモデルや拡張へ向かう依存のように、線にすると図が読めなくなるものは表だけに書く

### alias

- 英小文字のsnake_caseにする（例: `web_api`・`search_feature`）
- 前回のスナップショットと同じ要素には同じaliasを使う

## README.md

````markdown
# アーキテクチャのスナップショット: <タグ名または短いSHA>

| 項目 | 値 |
| --- | --- |
| 対象 | <タグ名>（タグが無ければ「タグなし」） |
| コミット | <フルSHA> |
| コミット日 | <YYYY-MM-DD> |
| 生成日 | <YYYY-MM-DD> |
| 未commitの変更 | なし（あればファイルを列挙する） |
| 種類 | Webサービス／Swift/SwiftUIアプリ／ライブラリ |

## 目次

- [1. システムコンテキスト](1_context.md)
- [2. コンテナ](2_containers.md)
- 3. コンポーネント
  - [<コンテナ名>](3_components/<alias>.md)

## 前回からの変更点

前回: [<前回の名前>](../<前回の名前>/README.md)（<前回のフルSHA>）

### 要素

| 段階 | 変更 | 要素 | 内容 |
| --- | --- | --- | --- |
| コンテナ | 追加 | `<alias>` | <何が増えたか> |

### 関係

- 追加: `<from>` → `<to>`（<内容>）
- 削除: なし

### 主なコミット

- `<短いSHA>` <件名>（<どの変更に対応するか>）

前回が無いときは、この節に「前回なし」とだけ書く。
````

## 1_context.md・2_containers.md・3_components/*.md

3つとも同じ並びにする。図の種類と、要素の表の列だけが違う。

````markdown
# <段階名>: <システム名またはコンテナ名>

<この図が何を示すか1〜2文>

```mermaid
C4Container
  title <題>
  Person(user, "利用者", "…")
  System_Boundary(app, "<システム名>") {
    Container(web_api, "API", "TypeScript, Hono", "…")
    ContainerDb(db, "DB", "PostgreSQL", "…")
  }
  System_Ext(mail, "メール配信", "…")
  Rel(user, web_api, "…", "HTTPS")
  Rel(web_api, db, "読み書きする", "SQL")
  Rel(web_api, mail, "送信を依頼する", "HTTPS")
```

## 要素

| alias | 名前 | 種類 | 役割 | 根拠 |
| --- | --- | --- | --- | --- |
| `web_api` | API | コンテナ | <何を受け持つか> | `apps/api/` |

## 関係

| from | to | 内容 | 根拠 |
| --- | --- | --- | --- |
| `web_api` | `db` | <何のために、何をするか> | `apps/api/src/db/client.ts` |

## コードから確認できなかったこと

- <何が分からないか。どこまで確認したか>
````

段階ごとの違い:

| ファイル | 図 | 段階名 | 要素の「種類」に入るもの |
| --- | --- | --- | --- |
| `1_context.md` | `C4Context` | システムコンテキスト | 人・システム・外部システム |
| `2_containers.md` | `C4Container` | コンテナ | 人・コンテナ・外部システム |
| `3_components/*.md` | `C4Component` | コンポーネント | 人・コンポーネント・他のコンテナ・外部システム |

- `3_components/*.md`の図では、対象のコンテナを`Container_Boundary`で囲み、中にコンポーネントを置く
  - 境界の外には、そのコンテナとやり取りする他のコンテナと外部システムだけを置く
  - ライブラリのように人がコンポーネントを直接呼ぶときは、人も境界の外に置く
- 根拠には、その要素や関係を確認したファイルかディレクトリを書く。人と外部システムは、それとやり取りするコードの場所を書く
