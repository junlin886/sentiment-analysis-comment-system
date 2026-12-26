-- 智能文本情感分析评论系统 · SQLite 表结构
-- 说明：5 张业务表（users / comments / results / keywords / reports）
--       1 张扩展表（sentiment_lexicon，用于后台维护情感词典）
-- 作者：课程项目小组

PRAGMA foreign_keys = ON;

-- 1. 用户表：登录注册与后台管理
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'user',      -- user / admin
    status        INTEGER NOT NULL DEFAULT 1,           -- 1 启用 / 0 停用
    created_at    TEXT    NOT NULL
);

-- 2. 评论表：原始文本，单条输入与批量导入都落这里
CREATE TABLE IF NOT EXISTS comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER,
    content    TEXT    NOT NULL,
    source     TEXT    NOT NULL DEFAULT '单条输入',      -- 数据来源
    batch_id   INTEGER,                                  -- 关联 reports.id
    created_at TEXT    NOT NULL,
    FOREIGN KEY (user_id)  REFERENCES users(id),
    FOREIGN KEY (batch_id) REFERENCES reports(id) ON DELETE SET NULL
);

-- 3. 分析结果表：三分类 + 置信度 + 概率 + 模型版本
CREATE TABLE IF NOT EXISTS results (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    comment_id     INTEGER NOT NULL UNIQUE,
    sentiment      TEXT    NOT NULL,                     -- 正面 / 中性 / 负面
    score          REAL    NOT NULL,                     -- 正向分 0~1
    confidence     REAL    NOT NULL,                     -- 置信度 0~1
    prob_positive  REAL    NOT NULL,
    prob_neutral   REAL    NOT NULL,
    prob_negative  REAL    NOT NULL,
    model_version  TEXT    NOT NULL,
    created_at     TEXT    NOT NULL,
    FOREIGN KEY (comment_id) REFERENCES comments(id) ON DELETE CASCADE
);

-- 4. 关键词表：每条结果 Top-10 关键词及权重
CREATE TABLE IF NOT EXISTS keywords (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id INTEGER NOT NULL,
    word      TEXT    NOT NULL,
    weight    REAL    NOT NULL,
    rank_no   INTEGER NOT NULL,
    FOREIGN KEY (result_id) REFERENCES results(id) ON DELETE CASCADE
);

-- 5. 分析报告表：批次汇总，导出时写入路径
CREATE TABLE IF NOT EXISTS reports (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_name     TEXT    NOT NULL,
    user_id        INTEGER,
    total          INTEGER NOT NULL DEFAULT 0,
    positive       INTEGER NOT NULL DEFAULT 0,
    neutral        INTEGER NOT NULL DEFAULT 0,
    negative       INTEGER NOT NULL DEFAULT 0,
    avg_confidence REAL    NOT NULL DEFAULT 0,
    export_path    TEXT,
    created_at     TEXT    NOT NULL
);

-- 6. 情感词典表：后台可增删，运行时叠加到内置词典上
CREATE TABLE IF NOT EXISTS sentiment_lexicon (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    word    TEXT    NOT NULL UNIQUE,
    polarity INTEGER NOT NULL,                           -- 1 正面 / -1 负面
    weight  REAL    NOT NULL DEFAULT 1.0,
    source  TEXT    NOT NULL DEFAULT '自定义'
);

CREATE INDEX IF NOT EXISTS idx_comments_created ON comments(created_at);
CREATE INDEX IF NOT EXISTS idx_results_sentiment ON results(sentiment);
CREATE INDEX IF NOT EXISTS idx_keywords_word ON keywords(word);
