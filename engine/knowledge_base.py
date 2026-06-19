import json
import sqlite3
from pathlib import Path
from typing import Optional

from utils.config import KNOWLEDGE_DB, ensure_dirs


class KnowledgeBase:
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or KNOWLEDGE_DB
        ensure_dirs()
        self._init_db()

    def _get_conn(self):
        return sqlite3.connect(str(self.db_path))

    def _init_db(self):
        schema_path = Path(__file__).parent.parent / "knowledge" / "schema.sql"
        seed_path = Path(__file__).parent.parent / "knowledge" / "seed_data.json"

        with self._get_conn() as conn:
            if schema_path.exists():
                with open(schema_path, "r", encoding="utf-8") as f:
                    conn.executescript(f.read())

            # Seed if empty
            cursor = conn.execute("SELECT COUNT(*) FROM known_crashes")
            if cursor.fetchone()[0] == 0:
                self._seed_from_json(conn, seed_path)

    def _seed_from_json(self, conn, seed_path: Path):
        if not seed_path.exists():
            return
        with open(seed_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        for item in data.get("known_crashes", []):
            conn.execute(
                """INSERT INTO known_crashes (category, pattern, mod_names, description, solution, references_url, severity)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    item["category"],
                    item["pattern"],
                    item.get("mod_names", ""),
                    item["description"],
                    item["solution"],
                    item.get("references_url", ""),
                    item.get("severity", "medium"),
                ),
            )

        for item in data.get("exit_codes", []):
            conn.execute(
                "INSERT OR IGNORE INTO exit_codes (code, meaning, suggestion) VALUES (?, ?, ?)",
                (item["code"], item["meaning"], item["suggestion"]),
            )

        for item in data.get("mod_conflicts", []):
            conn.execute(
                "INSERT OR IGNORE INTO mod_compatibility (mod_a, mod_b, status, description, fix_version) VALUES (?, ?, ?, ?, ?)",
                (
                    item["mod_a"],
                    item["mod_b"],
                    item["status"],
                    item.get("description", ""),
                    item.get("fix_version", ""),
                ),
            )

        conn.commit()

    def search(self, keyword: str, category: Optional[str] = None) -> list[dict]:
        with self._get_conn() as conn:
            conn.row_factory = sqlite3.Row
            if category:
                rows = conn.execute(
                    """SELECT * FROM known_crashes
                       WHERE (pattern LIKE ? OR description LIKE ? OR mod_names LIKE ?)
                       AND category = ?
                       ORDER BY severity DESC""",
                    (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%", category),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT * FROM known_crashes
                       WHERE pattern LIKE ? OR description LIKE ? OR mod_names LIKE ?
                       ORDER BY severity DESC""",
                    (f"%{keyword}%", f"%{keyword}%", f"%{keyword}%"),
                ).fetchall()
            return [dict(r) for r in rows]

    def check_compatibility(self, mod_a: str, mod_b: str) -> Optional[dict]:
        with self._get_conn() as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                """SELECT * FROM mod_compatibility
                   WHERE (LOWER(mod_a) = LOWER(?) AND LOWER(mod_b) = LOWER(?))
                      OR (LOWER(mod_a) = LOWER(?) AND LOWER(mod_b) = LOWER(?))""",
                (mod_a, mod_b, mod_b, mod_a),
            ).fetchone()
            if row:
                return dict(row)
        return None

    def get_exit_code(self, code: str) -> Optional[dict]:
        with self._get_conn() as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM exit_codes WHERE code = ?", (code,)
            ).fetchone()
            if row:
                return dict(row)
        return None

    def save_analysis(self, crash_type: str, mod_list: str, error_summary: str, solution: str):
        with self._get_conn() as conn:
            conn.execute(
                """INSERT INTO analysis_history (crash_type, mod_list, error_summary, solution)
                   VALUES (?, ?, ?, ?)""",
                (crash_type, mod_list, error_summary, solution),
            )
            conn.commit()
