-- 为日记增加记录类型与格志来源标识
-- 已有日记统一视为普通日记, 来源字段保持 NULL

ALTER TABLE diaries
  ADD COLUMN entry_kind VARCHAR(10) NOT NULL DEFAULT 'day' AFTER content_html,
  ADD COLUMN source VARCHAR(20) NULL DEFAULT NULL AFTER location_note,
  ADD COLUMN source_id VARCHAR(128) NULL DEFAULT NULL AFTER source,
  ADD UNIQUE INDEX uq_diary_source (user_id, source, source_id);

INSERT IGNORE INTO schema_version (version)
VALUES ('migration_20261210_gezhi_import.sql');
