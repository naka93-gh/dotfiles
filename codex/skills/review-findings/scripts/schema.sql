-- MEMO: 現在はリポジトリごとに独立して採番する。
-- 横断集計が必要になった時点で共通DBへの移行とプロジェクト識別子の追加を検討する。
CREATE TABLE reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_name TEXT NOT NULL,
    branch TEXT,
    target_type TEXT NOT NULL CHECK (target_type IN ('staged','unstaged','all','branch','commit')),
    base_commit TEXT,
    head_commit TEXT,
    diff_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    step_id TEXT
);

CREATE TABLE findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    review_id INTEGER NOT NULL REFERENCES reviews(id),
    severity TEXT NOT NULL CHECK (severity IN ('Critical','High','Medium','Low','Info')),
    title TEXT NOT NULL,
    file_path TEXT,
    line INTEGER CHECK (line > 0),
    issue TEXT,
    impact TEXT,
    reason TEXT,
    suggestion TEXT,
    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open','fixed','resolved','deferred','rejected','duplicate')),
    round INTEGER NOT NULL CHECK (round BETWEEN 1 AND 3),
    reviewer TEXT,
    duplicate_of INTEGER REFERENCES findings(id),
    recurrence_of INTEGER REFERENCES findings(id),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK ((status = 'duplicate') = (duplicate_of IS NOT NULL)),
    CHECK (duplicate_of <> id AND recurrence_of <> id)
);

CREATE INDEX findings_review ON findings(review_id);
CREATE INDEX findings_status ON findings(status, severity);

CREATE TABLE finding_histories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    finding_id INTEGER NOT NULL REFERENCES findings(id),
    previous_status TEXT NOT NULL,
    new_status TEXT NOT NULL,
    reason TEXT NOT NULL,
    commit_hash TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX history_finding ON finding_histories(finding_id, id);

CREATE TABLE requests (
    request_id TEXT PRIMARY KEY NOT NULL,
    operation TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    response TEXT NOT NULL,
    created_at TEXT NOT NULL
);

PRAGMA user_version = 2;
