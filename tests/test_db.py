import pytest
import sqlite3
import json
from src.yomitan_tool.db import (
    init_db,
    calculate_hash,
    sync_entries,
    fetch_pending_batch,
    save_translations,
    get_dictionary_stats
)

def test_db_init_and_hash():
    conn = init_db(":memory:")
    assert conn is not None
    payload = {"word": "日本語", "meaning": "Japanese"}
    h1 = calculate_hash(payload)
    h2 = calculate_hash({"meaning": "Japanese", "word": "日本語"}) # Key order independence
    assert h1 == h2
    assert len(h1) == 64

def test_sync_entries_detects_new_and_modified():
    conn = init_db(":memory:")
    entries_v1 = [
        ("term_bank_1.json", 0, "食べる", ["食べる", "たべる", "", "", 0, ["to eat"]]),
        ("term_bank_1.json", 1, "飲む", ["飲む", "のむ", "", "", 0, ["to drink"]])
    ]
    summary = sync_entries(conn, "test_dict", "zip_hash_v1", entries_v1)
    assert summary["new"] == 2
    assert summary["modified"] == 0
    assert summary["unchanged"] == 0

    stats = get_dictionary_stats(conn, "test_dict")
    assert stats["total_entries"] == 2
    assert stats["translated_entries"] == 0
    assert stats["pending_entries"] == 2

    # Fetch pending batch
    pending = fetch_pending_batch(conn, "test_dict", limit=10)
    assert len(pending) == 2
    assert pending[0]["entry_key"] == "食べる"

    # Save translation for 食べる
    saved = save_translations(conn, "test_dict", [{
        "bank_file": "term_bank_1.json",
        "bank_index": 0,
        "translated_payload": ["食べる", "たべる", "", "", 0, ["กิน"]]
    }])
    assert saved == 1

    stats_after_save = get_dictionary_stats(conn, "test_dict")
    assert stats_after_save["translated_entries"] == 1
    assert stats_after_save["pending_entries"] == 1

    # Sync again with v2 (1 modified, 1 unchanged)
    entries_v2 = [
        ("term_bank_1.json", 0, "食べる", ["食べる", "たべる", "", "", 0, ["to eat"]]), # unchanged
        ("term_bank_1.json", 1, "飲む", ["飲む", "のむ", "", "", 0, ["to drink; to swallow"]]) # modified!
    ]
    summary_v2 = sync_entries(conn, "test_dict", "zip_hash_v2", entries_v2)
    assert summary_v2["new"] == 0
    assert summary_v2["modified"] == 1
    assert summary_v2["unchanged"] == 1

    pending_v2 = fetch_pending_batch(conn, "test_dict", limit=10)
    assert len(pending_v2) == 1
    assert pending_v2[0]["entry_key"] == "飲む"
