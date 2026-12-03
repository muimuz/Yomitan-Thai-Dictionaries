import argparse
import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path
from typing import Any, Dict, List

from src.yomitan_tool.db import (
    fetch_pending_batch,
    get_dictionary_stats,
    get_origin_changes,
    get_sync_history,
    get_sync_run,
    init_db,
    save_translations,
    sync_entries,
)
from src.yomitan_tool.packager import package_dictionary
from src.yomitan_tool.parsers.dojg import parse_dojg_entry, rebuild_dojg_entry
from src.yomitan_tool.parsers.jitendex import (
    extract_jitendex_translatables,
    inject_jitendex_translations,
)
from src.yomitan_tool.parsers.kanjidic import (
    parse_kanjidic_entry,
    rebuild_kanjidic_entry,
)

DICTIONARY_CONFIG = {
    "dojg": {
        "origin_zip": "dictionaries/source/dojg-consolidated-v1_01.zip",
        "default_out_zip": "dictionaries/thai/dojg-consolidated-thai.zip",
        "title_suffix": " (ไทย)",
    },
    "kanjidic": {
        "origin_zip": "dictionaries/source/KANJIDIC_english.zip",
        "default_out_zip": "dictionaries/thai/KANJIDIC_thai.zip",
        "title_suffix": " (ไทย)",
    },
    "jitendex": {
        "origin_zip": "dictionaries/source/jitendex-yomitan.zip",
        "default_out_zip": "dictionaries/thai/jitendex-thai.zip",
        "title_suffix": " (ไทย)",
    },
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="yomitan_tool",
        description="Yomitan Thai Translation and Differential Engine",
    )
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    # Subcommand: sync
    sync_p = subparsers.add_parser("sync", help="Sync origin zip entries into SQLite cache")
    sync_p.add_argument("dict_name", choices=list(DICTIONARY_CONFIG.keys()), help="Dictionary identifier")
    sync_p.add_argument("--db", default="data/dictionary_cache.db", help="Path to SQLite database")

    changes_p = subparsers.add_parser("changes", help="Show source dictionary changes recorded by sync")
    changes_p.add_argument("dict_name", choices=list(DICTIONARY_CONFIG.keys()), help="Dictionary identifier")
    changes_p.add_argument("--run-id", type=int, help="Show changes from a specific sync run (default: latest)")
    changes_p.add_argument("--limit", type=int, default=100, help="Maximum changes to display (default: 100)")
    changes_p.add_argument("--out", help="Write displayed audit records as JSON")
    changes_p.add_argument("--db", default="data/dictionary_cache.db", help="Path to SQLite database")

    # Subcommand: status
    status_p = subparsers.add_parser("status", help="Show translation progress and statistics")
    status_p.add_argument("dict_name", nargs="?", choices=list(DICTIONARY_CONFIG.keys()), help="Dictionary identifier")
    status_p.add_argument("--db", default="data/dictionary_cache.db", help="Path to SQLite database")

    # Subcommand: export-batch
    export_p = subparsers.add_parser("export-batch", help="Export pending entries into JSON batch for translation")
    export_p.add_argument("dict_name", choices=list(DICTIONARY_CONFIG.keys()), help="Dictionary identifier")
    export_p.add_argument("--size", type=int, default=50, help="Batch size limit")
    export_p.add_argument("--out", required=True, help="Output JSON batch file path")
    export_p.add_argument("--db", default="data/dictionary_cache.db", help="Path to SQLite database")

    # Subcommand: import-batch
    import_p = subparsers.add_parser("import-batch", help="Import translated batch JSON into SQLite cache")
    import_p.add_argument("dict_name", choices=list(DICTIONARY_CONFIG.keys()), help="Dictionary identifier")
    import_p.add_argument("--in", dest="input_file", required=True, help="Input translated JSON file path")
    import_p.add_argument("--db", default="data/dictionary_cache.db", help="Path to SQLite database")

    # Subcommand: pack
    pack_p = subparsers.add_parser("pack", help="Package translated dictionary into Yomitan .zip")
    pack_p.add_argument("dict_name", choices=list(DICTIONARY_CONFIG.keys()), help="Dictionary identifier")
    pack_p.add_argument("--out", help="Output zip path")
    pack_p.add_argument("--db", default="data/dictionary_cache.db", help="Path to SQLite database")

    return parser


def run_sync(dict_name: str, db_path: str):
    config = DICTIONARY_CONFIG[dict_name]
    origin_zip_path = config["origin_zip"]
    if not os.path.exists(origin_zip_path):
        print(f"Error: Origin zip file '{origin_zip_path}' not found.")
        sys.exit(1)

    print(f"Calculating SHA-256 for '{origin_zip_path}'...")
    hasher = hashlib.sha256()
    with open(origin_zip_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    zip_hash = hasher.hexdigest()

    conn = init_db(db_path)

    def entries_generator():
        with zipfile.ZipFile(origin_zip_path, "r") as z:
            bank_items = sorted(
                (item for item in z.infolist() if item.filename.endswith(".json") and
                 ("term_bank_" in item.filename or "kanji_bank_" in item.filename)),
                key=lambda item: item.filename,
            )
            for item in bank_items:
                bank_data = json.loads(z.read(item.filename).decode("utf-8"))
                for idx, entry in enumerate(bank_data):
                    entry_key = entry[0] if len(entry) > 0 else f"entry_{idx}"
                    yield (item.filename, idx, str(entry_key), entry)

    print(f"Syncing entries for '{dict_name}' into database...")
    summary = sync_entries(conn, dict_name, zip_hash, entries_generator())
    stats = get_dictionary_stats(conn, dict_name)
    print(
        f"Sync complete for '{dict_name}': Added: {summary['new']}, Modified: {summary['modified']}, Removed: {summary['removed']}, Unchanged: {summary['unchanged']}"
    )
    print(f"Audit run: {summary['run_id']}" + (" (initial baseline; no before/after history exists)" if summary["baseline"] else ""))
    print(f"View recorded changes with: python -m src.yomitan_tool.cli changes {dict_name} --run-id {summary['run_id']}")
    print(
        f"Total: {stats['total_entries']}, Translated: {stats['translated_entries']}, Pending: {stats['pending_entries']}"
    )


def run_status(dict_name: str | None, db_path: str):
    conn = init_db(db_path)
    names = [dict_name] if dict_name else list(DICTIONARY_CONFIG.keys())
    print(f"\n=== Yomitan Dictionary Translation Status ===")
    for name in names:
        stats = get_dictionary_stats(conn, name)
        total = stats["total_entries"]
        trans = stats["translated_entries"]
        pend = stats["pending_entries"]
        pct = (trans / total * 100) if total > 0 else 0.0
        print(f"[{name.upper()}] Total: {total:,} | Translated: {trans:,} ({pct:.1f}%) | Pending: {pend:,}")
    print()


def run_changes(dict_name: str, run_id: int | None, limit: int, out_file: str | None, db_path: str):
    conn = init_db(db_path)
    if run_id is None:
        history = get_sync_history(conn, dict_name, limit=1)
        if not history:
            print(f"No sync history for '{dict_name}'. Run sync after establishing the source baseline.")
            return
        run_id = history[0]["id"]
    records = get_origin_changes(conn, dict_name, run_id=run_id, limit=limit)
    run = get_sync_run(conn, dict_name, run_id)
    if run is None:
        print(f"No sync run {run_id} for '{dict_name}'.")
        return
    total = run["added"] + run["modified"] + run["removed"]
    print(f"[{dict_name}] sync #{run_id}: +{run['added']} ~{run['modified']} -{run['removed']} (unchanged {run['unchanged']})")
    if out_file:
        payload = []
        for row in records:
            row["old_payload"] = json.loads(row["old_payload"]) if row["old_payload"] is not None else None
            row["new_payload"] = json.loads(row["new_payload"]) if row["new_payload"] is not None else None
            row["old_translation"] = json.loads(row["old_translation"]) if row["old_translation"] is not None else None
            row["field_diff"] = json.loads(row["field_diff"])
            payload.append(row)
        Path(out_file).write_text(json.dumps({"run": run, "total_changes": total, "changes": payload}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Wrote {len(records)} audit records to {out_file}")
        return
    if not records:
        print("No entry-level changes recorded for this sync.")
        return
    for row in records:
        location = f"{row['bank_file']}[{row['new_index'] if row['new_index'] is not None else row['old_index']}]"
        print(f"\n{row['change_type'].upper():8} {location}  {row['entry_key'] or ''}")
        if row["change_type"] == "modified":
            for diff in json.loads(row["field_diff"]):
                before = json.dumps(diff["old"], ensure_ascii=False)
                after = json.dumps(diff["new"], ensure_ascii=False)
                print(f"  {diff['path']}: {before[:240]} -> {after[:240]}")
            if row["old_translation"] is not None:
                print("  Previous translation retained in audit JSON (old_translation).")
        else:
            snapshot = row["new_payload"] if row["new_payload"] is not None else row["old_payload"]
            print(f"  Source entry: {snapshot[:240]}" + ("..." if len(snapshot) > 240 else ""))
    if len(records) < total:
        print(f"\nShowing {len(records)} of {total}; pass --out <file.json> to save the detailed snapshots.")


def run_export_batch(dict_name: str, size: int, out_file: str, db_path: str):
    conn = init_db(db_path)
    raw_pending = fetch_pending_batch(conn, dict_name, limit=size)
    if not raw_pending:
        print(f"No pending entries for '{dict_name}'. All caught up!")
        return

    export_items = []
    for item in raw_pending:
        payload = item["origin_payload"]
        bank_file = item["bank_file"]
        bank_index = item["bank_index"]
        entry_key = item["entry_key"]

        if dict_name == "dojg":
            parsed = parse_dojg_entry(payload)
            export_items.append({
                "bank_file": bank_file,
                "bank_index": bank_index,
                "entry_key": entry_key,
                "headword": parsed["headword"],
                "category": parsed["category"],
                "explanation": parsed["explanation"],
                "meaning": parsed["meaning"],
                "connection": parsed["connection"],
                "examples": parsed["examples"],
                "raw_payload": payload,
            })
        elif dict_name == "kanjidic":
            parsed = parse_kanjidic_entry(payload)
            export_items.append({
                "bank_file": bank_file,
                "bank_index": bank_index,
                "entry_key": entry_key,
                "kanji": parsed["kanji"],
                "onyomi": parsed["onyomi"],
                "kunyomi": parsed["kunyomi"],
                "tags": parsed["tags"],
                "meanings": parsed["meanings"],
                "stats": parsed["stats"],
                "raw_payload": payload,
            })
        elif dict_name == "jitendex":
            parsed = extract_jitendex_translatables(payload)
            export_items.append({
                "bank_file": bank_file,
                "bank_index": bank_index,
                "entry_key": entry_key,
                "term": parsed["term"],
                "reading": parsed["reading"],
                "glossaries": parsed["glossaries"],
                "raw_payload": payload,
            })

    out_path = Path(out_file)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(export_items, f, ensure_ascii=False, indent=2)

    print(f"Exported {len(export_items)} pending entries to '{out_file}'.")


def run_import_batch(dict_name: str, input_file: str, db_path: str):
    if not os.path.exists(input_file):
        print(f"Error: Input batch file '{input_file}' not found.")
        sys.exit(1)

    with open(input_file, "r", encoding="utf-8") as f:
        items = json.load(f)

    conn = init_db(db_path)
    translations_to_save = []

    for item in items:
        bank_file = item["bank_file"]
        bank_index = item["bank_index"]
        raw_payload = item["raw_payload"]

        if dict_name == "dojg":
            translated_data = {
                "explanation_th": item.get("explanation_th", item.get("explanation", "")),
                "meaning_th": item.get("meaning_th", item.get("meaning", "")),
                "connection_th": item.get("connection_th", item.get("connection", "")),
                "examples_th": item.get("examples_th", []),
            }
            rebuilt = rebuild_dojg_entry(raw_payload, translated_data)
        elif dict_name == "kanjidic":
            thai_meanings = item.get("thai_meanings", item.get("meanings", []))
            rebuilt = rebuild_kanjidic_entry(raw_payload, thai_meanings)
        elif dict_name == "jitendex":
            th_map = item.get("translations_th", {})
            rebuilt = inject_jitendex_translations(raw_payload, th_map)
        else:
            rebuilt = raw_payload

        translations_to_save.append({
            "bank_file": bank_file,
            "bank_index": bank_index,
            "translated_payload": rebuilt,
        })

    saved = save_translations(conn, dict_name, translations_to_save)
    print(f"Imported and saved {saved} translations for '{dict_name}'.")


def run_pack(dict_name: str, out_file: str | None, db_path: str):
    config = DICTIONARY_CONFIG[dict_name]
    origin_zip = config["origin_zip"]
    out_zip = out_file or config["default_out_zip"]
    title_suffix = config["title_suffix"]

    conn = init_db(db_path)
    print(f"Packaging '{dict_name}' into '{out_zip}'...")
    res = package_dictionary(origin_zip, out_zip, dict_name, conn, title_suffix)
    print(f"Successfully created Thai dictionary package: '{res}'")


def main(args: List[str] | None = None):
    parser = build_parser()
    parsed_args = parser.parse_args(args)

    if parsed_args.subcommand == "sync":
        run_sync(parsed_args.dict_name, parsed_args.db)
    elif parsed_args.subcommand == "status":
        run_status(parsed_args.dict_name, parsed_args.db)
    elif parsed_args.subcommand == "changes":
        run_changes(parsed_args.dict_name, parsed_args.run_id, parsed_args.limit, parsed_args.out, parsed_args.db)
    elif parsed_args.subcommand == "export-batch":
        run_export_batch(parsed_args.dict_name, parsed_args.size, parsed_args.out, parsed_args.db)
    elif parsed_args.subcommand == "import-batch":
        run_import_batch(parsed_args.dict_name, parsed_args.input_file, parsed_args.db)
    elif parsed_args.subcommand == "pack":
        run_pack(parsed_args.dict_name, parsed_args.out, parsed_args.db)


if __name__ == "__main__":
    main()
