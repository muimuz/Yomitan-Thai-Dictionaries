import hashlib
import json
import sqlite3
from collections import defaultdict, deque
from itertools import groupby
from typing import Any, Dict, Iterable, List, Optional, Tuple


def calculate_hash(payload: Any) -> str:
    """Calculate deterministic SHA-256 hash of a JSON-serializable object."""
    canonical_json = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


def init_db(db_path: str = "data/dictionary_cache.db") -> sqlite3.Connection:
    """Initialize SQLite database with required schema and indexes."""
    if db_path != ":memory:":
        from pathlib import Path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    with conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dictionaries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                origin_filename TEXT,
                origin_zip_hash TEXT,
                target_filename TEXT,
                version TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dict_id INTEGER NOT NULL,
                bank_file TEXT NOT NULL,
                bank_index INTEGER NOT NULL,
                entry_key TEXT NOT NULL,
                origin_hash TEXT NOT NULL,
                origin_payload TEXT NOT NULL,
                translated_payload TEXT,
                status TEXT NOT NULL DEFAULT 'pending', -- 'pending', 'translated', 'error'
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (dict_id) REFERENCES dictionaries (id),
                UNIQUE(dict_id, bank_file, bank_index)
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_entries_dict_status
            ON entries (dict_id, status)
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_entries_lookup
            ON entries (dict_id, bank_file, bank_index)
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sync_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dict_id INTEGER NOT NULL,
                zip_hash TEXT NOT NULL,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                added INTEGER NOT NULL DEFAULT 0,
                modified INTEGER NOT NULL DEFAULT 0,
                removed INTEGER NOT NULL DEFAULT 0,
                unchanged INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (dict_id) REFERENCES dictionaries (id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS origin_changes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                change_type TEXT NOT NULL,
                bank_file TEXT NOT NULL,
                old_index INTEGER,
                new_index INTEGER,
                entry_key TEXT,
                identity_key TEXT,
                old_hash TEXT,
                new_hash TEXT,
                old_payload TEXT,
                new_payload TEXT,
                old_translation TEXT,
                field_diff TEXT NOT NULL,
                FOREIGN KEY (run_id) REFERENCES sync_runs (id)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_origin_changes_run ON origin_changes(run_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sync_runs_dict ON sync_runs(dict_id, id)")
    return conn


def get_or_create_dict(conn: sqlite3.Connection, name: str) -> int:
    """Retrieve dictionary id or insert new dictionary record."""
    cur = conn.execute("SELECT id FROM dictionaries WHERE name = ?", (name,))
    row = cur.fetchone()
    if row:
        return row["id"]
    with conn:
        cur = conn.execute("INSERT INTO dictionaries (name) VALUES (?)", (name,))
        return cur.lastrowid


def sync_entries(
    conn: sqlite3.Connection,
    dict_name: str,
    zip_hash: str,
    entries_iter: Iterable[Tuple[str, int, str, Any]],
) -> Dict[str, int]:
    """
    Sync entries from origin bank into database.
    entries_iter yields rows grouped by bank_file:
    (bank_file, bank_index, entry_key, raw_payload).
    Returns counts and the persistent audit run id. Matching uses content and
    dictionary identity first, so inserting/reordering rows does not mark every
    following entry as modified.
    """
    dict_id = get_or_create_dict(conn, dict_name)
    dictionary = conn.execute("SELECT origin_zip_hash FROM dictionaries WHERE id = ?", (dict_id,)).fetchone()
    baseline = dictionary["origin_zip_hash"] is None and conn.execute(
        "SELECT COUNT(*) FROM entries WHERE dict_id = ?", (dict_id,)
    ).fetchone()[0] == 0
    counts = {"new": 0, "modified": 0, "removed": 0, "unchanged": 0}
    with conn:
        run_id = conn.execute(
            "INSERT INTO sync_runs(dict_id, zip_hash) VALUES (?, ?)", (dict_id, zip_hash)
        ).lastrowid
        conn.execute(
            "UPDATE dictionaries SET origin_zip_hash = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (zip_hash, dict_id),
        )

        old_files = {r[0] for r in conn.execute("SELECT DISTINCT bank_file FROM entries WHERE dict_id = ?", (dict_id,))}

        def bank_groups():
            seen = set()
            for bank_file, group in groupby(entries_iter, key=lambda item: item[0]):
                if bank_file in seen:
                    raise ValueError(f"entries_iter must group rows by bank_file; repeated {bank_file!r}")
                seen.add(bank_file)
                yield bank_file, group
            for bank_file in sorted(old_files - seen):
                yield bank_file, ()

        for bank_file, source_rows in bank_groups():
            old_rows = conn.execute(
                "SELECT id, bank_index, entry_key, origin_hash, origin_payload, translated_payload FROM entries WHERE dict_id = ? AND bank_file = ? ORDER BY bank_index",
                (dict_id, bank_file),
            ).fetchall()
            new_rows = [
                (bank_index, entry_key, payload, calculate_hash(payload), _identity_key(dict_name, payload, entry_key))
                for _, bank_index, entry_key, payload in source_rows
            ]
            old_unmatched = set(range(len(old_rows)))
            new_unmatched = set(range(len(new_rows)))
            matches: Dict[int, int] = {}

            def match_by(key_fn):
                old_index = defaultdict(deque)
                new_index = defaultdict(deque)
                for oi in sorted(old_unmatched):
                    old_index[key_fn(old_rows[oi], True)].append(oi)
                for ni in sorted(new_unmatched):
                    new_index[key_fn(new_rows[ni], False)].append(ni)
                for key, old_queue in old_index.items():
                    new_queue = new_index.get(key)
                    while old_queue and new_queue:
                        oi, ni = old_queue.popleft(), new_queue.popleft()
                        old_unmatched.remove(oi)
                        new_unmatched.remove(ni)
                        matches[ni] = oi

            match_by(lambda row, old: row["origin_hash"] if old else row[3])
            match_by(lambda row, old: _identity_key(dict_name, json.loads(row["origin_payload"]), row["entry_key"]) if old else row[4])

            # Remove vanished entries and free all matched slots before assigning new indexes.
            for oi in sorted(old_unmatched):
                old = old_rows[oi]
                counts["removed"] += 1
                if not baseline:
                    _record_origin_change(conn, run_id, "removed", bank_file, old["bank_index"], None,
                        old["entry_key"], _identity_key(dict_name, json.loads(old["origin_payload"]), old["entry_key"]),
                        old["origin_hash"], None, old["origin_payload"], None, old["translated_payload"],
                        [{"path": "/", "old": json.loads(old["origin_payload"]), "new": None}])
                conn.execute("DELETE FROM entries WHERE id = ?", (old["id"],))
            for oi in matches.values():
                conn.execute("UPDATE entries SET bank_index = ? WHERE id = ?", (-old_rows[oi]["id"], old_rows[oi]["id"]))

            for ni, oi in matches.items():
                new_index, entry_key, payload, new_hash, identity = new_rows[ni]
                old = old_rows[oi]
                old_payload = old["origin_payload"]
                if old["origin_hash"] == new_hash:
                    counts["unchanged"] += 1
                    conn.execute(
                        "UPDATE entries SET bank_index = ?, entry_key = ? WHERE id = ?",
                        (new_index, str(entry_key), old["id"]),
                    )
                    continue
                counts["modified"] += 1
                new_payload = json.dumps(payload, ensure_ascii=False)
                diff = _payload_diff(json.loads(old_payload), payload)
                if not baseline:
                    _record_origin_change(conn, run_id, "modified", bank_file, old["bank_index"], new_index,
                        str(entry_key), identity, old["origin_hash"], new_hash, old_payload, new_payload,
                        old["translated_payload"], diff)
                conn.execute(
                    "UPDATE entries SET bank_index = ?, entry_key = ?, origin_hash = ?, origin_payload = ?, translated_payload = NULL, status = 'pending', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (new_index, str(entry_key), new_hash, new_payload, old["id"]),
                )

            for ni in sorted(new_unmatched):
                new_index, entry_key, payload, new_hash, identity = new_rows[ni]
                counts["new"] += 1
                new_payload = json.dumps(payload, ensure_ascii=False)
                if not baseline:
                    _record_origin_change(conn, run_id, "added", bank_file, None, new_index,
                        str(entry_key), identity, None, new_hash, None, new_payload, None,
                        [{"path": "/", "old": None, "new": payload}])
                conn.execute(
                    "INSERT INTO entries(dict_id, bank_file, bank_index, entry_key, origin_hash, origin_payload, status) VALUES (?, ?, ?, ?, ?, ?, 'pending')",
                    (dict_id, bank_file, new_index, str(entry_key), new_hash, new_payload),
                )

        conn.execute(
            "UPDATE sync_runs SET added = ?, modified = ?, removed = ?, unchanged = ? WHERE id = ?",
            (counts["new"], counts["modified"], counts["removed"], counts["unchanged"], run_id),
        )
    return {**counts, "run_id": run_id, "baseline": baseline}


def _identity_key(dict_name: str, payload: Any, entry_key: str) -> str:
    """Stable logical identity for matching entries across bank reordering."""
    parts: List[Any] = [entry_key]
    if isinstance(payload, list):
        if dict_name == "dojg":
            parts = payload[:2]
        elif dict_name == "jitendex":
            parts = [payload[i] if i < len(payload) else None for i in (0, 1, 6)]
        elif dict_name == "kanjidic":
            parts = payload[:1]
    return json.dumps(parts, ensure_ascii=False, separators=(",", ":"))


def _payload_diff(old: Any, new: Any, path: str = "") -> List[Dict[str, Any]]:
    if isinstance(old, dict) and isinstance(new, dict):
        result = []
        for key in sorted(set(old) | set(new)):
            result.extend(_payload_diff(old.get(key), new.get(key), f"{path}/{key}"))
        return result
    if isinstance(old, list) and isinstance(new, list):
        result = []
        for i in range(max(len(old), len(new))):
            a = old[i] if i < len(old) else None
            b = new[i] if i < len(new) else None
            result.extend(_payload_diff(a, b, f"{path}/{i}"))
        return result
    if old != new:
        return [{"path": path or "/", "old": old, "new": new}]
    return []


def _record_origin_change(conn, run_id, change_type, bank_file, old_index, new_index,
                          entry_key, identity_key, old_hash, new_hash, old_payload,
                          new_payload, old_translation, field_diff):
    conn.execute(
        """INSERT INTO origin_changes(run_id, change_type, bank_file, old_index, new_index,
           entry_key, identity_key, old_hash, new_hash, old_payload, new_payload,
           old_translation, field_diff) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (run_id, change_type, bank_file, old_index, new_index, entry_key, identity_key,
         old_hash, new_hash, old_payload, new_payload, old_translation,
         json.dumps(field_diff, ensure_ascii=False)),
    )


def get_sync_history(conn: sqlite3.Connection, dict_name: str, limit: int = 20) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """SELECT r.* FROM sync_runs r JOIN dictionaries d ON d.id = r.dict_id
           WHERE d.name = ? ORDER BY r.id DESC LIMIT ?""", (dict_name, limit)
    ).fetchall()
    return [dict(row) for row in rows]


def get_sync_run(conn: sqlite3.Connection, dict_name: str, run_id: int) -> Optional[Dict[str, Any]]:
    row = conn.execute(
        """SELECT r.* FROM sync_runs r JOIN dictionaries d ON d.id = r.dict_id
           WHERE d.name = ? AND r.id = ?""", (dict_name, run_id)
    ).fetchone()
    return dict(row) if row else None


def get_origin_changes(conn: sqlite3.Connection, dict_name: str, run_id: Optional[int] = None,
                       limit: Optional[int] = None) -> List[Dict[str, Any]]:
    query = """SELECT c.* FROM origin_changes c JOIN sync_runs r ON r.id = c.run_id
               JOIN dictionaries d ON d.id = r.dict_id WHERE d.name = ?"""
    args: List[Any] = [dict_name]
    if run_id is not None:
        query += " AND c.run_id = ?"
        args.append(run_id)
    query += " ORDER BY c.id"
    if limit is not None:
        query += " LIMIT ?"
        args.append(limit)
    return [dict(row) for row in conn.execute(query, args).fetchall()]


def fetch_pending_batch(
    conn: sqlite3.Connection,
    dict_name: str,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """Fetch up to limit pending entries for translation."""
    cur = conn.execute(
        """
        SELECT e.bank_file, e.bank_index, e.entry_key, e.origin_payload
        FROM entries e
        JOIN dictionaries d ON e.dict_id = d.id
        WHERE d.name = ? AND e.status = 'pending'
        ORDER BY e.bank_file, e.bank_index
        LIMIT ?
        """,
        (dict_name, limit),
    )
    results = []
    for row in cur.fetchall():
        results.append(
            {
                "bank_file": row["bank_file"],
                "bank_index": row["bank_index"],
                "entry_key": row["entry_key"],
                "origin_payload": json.loads(row["origin_payload"]),
            }
        )
    return results


def save_translations(
    conn: sqlite3.Connection,
    dict_name: str,
    translations: List[Dict[str, Any]],
) -> int:
    """
    Save translated payloads.
    Each item in translations must have: bank_file, bank_index, translated_payload
    """
    dict_id = get_or_create_dict(conn, dict_name)
    update_data = [
        (
            json.dumps(t["translated_payload"], ensure_ascii=False),
            dict_id,
            t["bank_file"],
            t["bank_index"],
        )
        for t in translations
    ]
    with conn:
        cur = conn.executemany(
            """
            UPDATE entries
            SET translated_payload = ?, status = 'translated', updated_at = CURRENT_TIMESTAMP
            WHERE dict_id = ? AND bank_file = ? AND bank_index = ?
            """,
            update_data,
        )
        return cur.rowcount


def get_dictionary_stats(conn: sqlite3.Connection, dict_name: str) -> Dict[str, Any]:
    """Return dictionary progress statistics."""
    cur = conn.execute(
        """
        SELECT 
            COUNT(*) as total_entries,
            SUM(CASE WHEN status = 'translated' THEN 1 ELSE 0 END) as translated_entries,
            SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) as pending_entries
        FROM entries e
        JOIN dictionaries d ON e.dict_id = d.id
        WHERE d.name = ?
        """,
        (dict_name,),
    )
    row = cur.fetchone()
    if not row:
        return {"total_entries": 0, "translated_entries": 0, "pending_entries": 0}
    return {
        "total_entries": row["total_entries"] or 0,
        "translated_entries": row["translated_entries"] or 0,
        "pending_entries": row["pending_entries"] or 0,
    }
