import zipfile
import json
import sqlite3
from src.yomitan_tool.db import init_db, sync_entries, save_translations
from src.yomitan_tool.packager import package_dictionary

def test_package_dictionary(tmp_path):
    origin_zip = tmp_path / "mock_origin.zip"
    index_data = {
        "title": "Mock Dictionary",
        "format": 3,
        "revision": "2026-01-01",
        "targetLanguage": "en",
        "isUpdatable": True,
        "indexUrl": "https://example.com/index.json",
        "downloadUrl": "https://example.com/dict.zip",
    }
    bank_data = [
        ["本", "ほん", "", "", 0, ["book"]]
    ]
    with zipfile.ZipFile(origin_zip, "w") as z:
        z.writestr("index.json", json.dumps(index_data))
        z.writestr("term_bank_1.json", json.dumps(bank_data))

    conn = init_db(":memory:")
    sync_entries(conn, "mock_dict", "mock_hash", [("term_bank_1.json", 0, "本", bank_data[0])])
    save_translations(conn, "mock_dict", [{
        "bank_file": "term_bank_1.json",
        "bank_index": 0,
        "translated_payload": ["本", "ほん", "", "", 0, ["หนังสือ"]]
    }])

    out_zip = tmp_path / "mock_thai.zip"
    package_dictionary(str(origin_zip), str(out_zip), "mock_dict", conn, title_suffix=" (ไทย)")

    assert out_zip.exists()
    with zipfile.ZipFile(out_zip, "r") as z:
        out_idx = json.loads(z.read("index.json"))
        assert out_idx["targetLanguage"] == "th"
        assert "ไทย" in out_idx["title"]
        assert out_idx["isUpdatable"] is False
        assert "indexUrl" not in out_idx
        assert "downloadUrl" not in out_idx
        out_bank = json.loads(z.read("term_bank_1.json"))
        assert out_bank[0][5] == ["หนังสือ"]
