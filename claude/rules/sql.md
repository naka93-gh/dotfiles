---
paths:
  - "**/*.sql"
---

## SQL

- キーワードは大文字で書く（`SELECT`、`LEFT JOIN`、`WHERE`）
- 取得系はわかりやすさ重視で、なるべくCTE（WITH句）を使う

### 安全性

- 値はプレースホルダで渡し、文字列連結でSQLを組み立てない
- `UPDATE`と`DELETE`には必ず`WHERE`を付ける

### パフォーマンス

- `WHERE`の列に関数をかけず、インデックスが使える形で書く
  - 例: `WHERE DATE(created_at) = '2026-01-01'`ではなく`WHERE created_at >= '2026-01-01' AND created_at < '2026-01-02'`
