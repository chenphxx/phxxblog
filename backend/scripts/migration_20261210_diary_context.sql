-- 为日记增加状态、天气与地点快照
-- 已有日记不回填, 新字段保持 NULL

ALTER TABLE diaries
  ADD COLUMN statuses JSON NULL AFTER entry_date,
  ADD COLUMN weather VARCHAR(20) NULL DEFAULT NULL AFTER statuses,
  ADD COLUMN location_address VARCHAR(200) NULL DEFAULT NULL AFTER weather,
  ADD COLUMN location_note VARCHAR(255) NULL DEFAULT NULL AFTER location_address;

INSERT IGNORE INTO schema_version (version)
VALUES ('migration_20261210_diary_context.sql');
