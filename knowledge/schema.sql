CREATE TABLE IF NOT EXISTS known_crashes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    pattern TEXT NOT NULL,
    mod_names TEXT,
    description TEXT NOT NULL,
    solution TEXT NOT NULL,
    references_url TEXT,
    severity TEXT DEFAULT 'medium'
);

CREATE TABLE IF NOT EXISTS mod_compatibility (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mod_a TEXT NOT NULL,
    mod_b TEXT NOT NULL,
    status TEXT NOT NULL,
    description TEXT,
    fix_version TEXT,
    reference TEXT
);

CREATE TABLE IF NOT EXISTS exit_codes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    meaning TEXT NOT NULL,
    suggestion TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS analysis_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    crash_type TEXT,
    mod_list TEXT,
    error_summary TEXT,
    solution TEXT,
    resolved INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_known_crashes_pattern ON known_crashes(pattern);
CREATE INDEX IF NOT EXISTS idx_known_crashes_category ON known_crashes(category);
CREATE INDEX IF NOT EXISTS idx_mod_compatibility_mods ON mod_compatibility(mod_a, mod_b);
