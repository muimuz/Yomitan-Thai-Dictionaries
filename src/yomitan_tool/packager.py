import json
import re
import sqlite3
import zipfile
from pathlib import Path
from src.yomitan_tool.parsers.dojg import format_bilingual_dojg_entry
from src.yomitan_tool.parsers.jitendex import format_bilingual_jitendex_entry
from src.yomitan_tool.parsers.kanjidic import format_bilingual_kanjidic_entry


# Stable GitHub Release assets. The release workflow refreshes these assets on
# every dictionary publication, so installed Yomitan copies can check upstream.
UPDATE_CHANNELS = {
    "dojg": {
        "index_url": "https://github.com/muimuz/Yomitan-Thai-Dictionaries/releases/latest/download/dojg-thai-index.json",
        "download_url": "https://github.com/muimuz/Yomitan-Thai-Dictionaries/releases/latest/download/dojg-consolidated-thai.zip",
    },
    "kanjidic": {
        "index_url": "https://github.com/muimuz/Yomitan-Thai-Dictionaries/releases/latest/download/kanjidic-thai-index.json",
        "download_url": "https://github.com/muimuz/Yomitan-Thai-Dictionaries/releases/latest/download/KANJIDIC_thai.zip",
    },
    "jitendex": {
        "index_url": "https://github.com/muimuz/Yomitan-Thai-Dictionaries/releases/latest/download/jitendex-thai-index.json",
        "download_url": "https://github.com/muimuz/Yomitan-Thai-Dictionaries/releases/latest/download/jitendex-thai.zip",
    },
}

REVISION_PATTERN = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")

KANJIDIC_ATTRIBUTION = (
    "KANJIDIC material is from the Electronic Dictionary Research and Development Group (EDRDG) "
    "and is licensed under CC BY-SA 4.0. This Thai edition is a modified version. "
    "https://creativecommons.org/licenses/by-sa/4.0/"
)
THAI_TRANSLATION_CREDIT = "คำแปลและจัดทำฉบับภาษาไทยโดย muimuz"
THAI_TRANSLATION_ATTRIBUTION = "Thai translation and adaptation: muimuz (2026)."


def _next_revision(zip_path: Path) -> str:
    """Return the next patch version from the previously packaged dictionary."""
    if not zip_path.exists():
        return "1.0.0"

    with zipfile.ZipFile(zip_path, "r") as existing_zip:
        previous_index = json.loads(existing_zip.read("index.json").decode("utf-8"))

    previous_revision = str(previous_index.get("revision", ""))
    match = REVISION_PATTERN.fullmatch(previous_revision)
    if match is None:
        # Migrate existing date-based revisions to the initial semantic version.
        return "1.0.0"

    major, minor, patch = (int(part) for part in match.groups())
    return f"{major}.{minor}.{patch + 1}"


def package_dictionary(
    zip_in_path: str,
    zip_out_path: str,
    dict_name: str,
    conn: sqlite3.Connection,
    title_suffix: str = " (ไทย)",
) -> str:
    """
    Read origin Yomitan .zip, replace translated entries from DB, update index.json,
    and output a new Yomitan .zip without modifying the origin.
    """
    in_path = Path(zip_in_path)
    out_path = Path(zip_out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    next_revision = _next_revision(out_path)

    # Get dictionary ID
    cur = conn.execute("SELECT id, title_suffix FROM (SELECT id, '' as title_suffix FROM dictionaries WHERE name = ?)", (dict_name,))
    row = cur.fetchone()
    dict_id = row[0] if row else 0

    with zipfile.ZipFile(in_path, "r") as z_in, zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as z_out:
        for item in z_in.infolist():
            filename = item.filename
            data = z_in.read(filename)

            if filename == "index.json":
                idx_data = json.loads(data.decode("utf-8"))
                # Update metadata for Thai version
                original_title = idx_data.get("title", dict_name)
                if title_suffix and title_suffix not in original_title:
                    idx_data["title"] = f"{original_title}{title_suffix}"
                if dict_name == "kanjidic":
                    attribution = str(idx_data.get("attribution", "")).strip()
                    if KANJIDIC_ATTRIBUTION not in attribution:
                        idx_data["attribution"] = "\n\n".join(
                            value for value in (attribution, KANJIDIC_ATTRIBUTION) if value
                        )
                if dict_name in UPDATE_CHANNELS:
                    description = str(idx_data.get("description", "")).strip()
                    if THAI_TRANSLATION_CREDIT not in description:
                        idx_data["description"] = "\n\n".join(
                            value for value in (THAI_TRANSLATION_CREDIT, description) if value
                        )
                    attribution = str(idx_data.get("attribution", "")).strip()
                    if THAI_TRANSLATION_ATTRIBUTION not in attribution:
                        idx_data["attribution"] = "\n\n".join(
                            value for value in (attribution, THAI_TRANSLATION_ATTRIBUTION) if value
                        )
                idx_data["targetLanguage"] = "th"
                idx_data["revision"] = next_revision
                update_channel = UPDATE_CHANNELS.get(dict_name)
                if update_channel:
                    idx_data["isUpdatable"] = True
                    idx_data["indexUrl"] = update_channel["index_url"]
                    idx_data["downloadUrl"] = update_channel["download_url"]
                else:
                    idx_data["isUpdatable"] = False
                    idx_data.pop("indexUrl", None)
                    idx_data.pop("downloadUrl", None)
                z_out.writestr(filename, json.dumps(idx_data, ensure_ascii=False, indent=2))

            elif filename.endswith(".json") and ("term_bank_" in filename or "kanji_bank_" in filename):
                bank_cur = conn.execute(
                    """
                    SELECT bank_index, translated_payload
                    FROM entries
                    WHERE dict_id = ? AND bank_file = ? AND status = 'translated'
                    """,
                    (dict_id, filename),
                )
                trans_for_bank = {r[0]: json.loads(r[1]) for r in bank_cur.fetchall()}

                if trans_for_bank:
                    bank_data = json.loads(data.decode("utf-8"))
                    for idx, trans_entry in trans_for_bank.items():
                        if idx < len(bank_data):
                            source_entry = bank_data[idx]
                            if dict_name == "kanjidic":
                                trans_entry = format_bilingual_kanjidic_entry(source_entry, trans_entry)
                            elif dict_name == "jitendex":
                                trans_entry = format_bilingual_jitendex_entry(source_entry, trans_entry)
                            elif dict_name == "dojg":
                                trans_entry = format_bilingual_dojg_entry(source_entry, trans_entry)
                            bank_data[idx] = trans_entry
                    z_out.writestr(filename, json.dumps(bank_data, ensure_ascii=False))
                else:
                    z_out.writestr(item, data)

            elif filename == "tag_bank_1.json" and dict_name == "jitendex":
                from src.yomitan_tool.jitendex_locale import DEF_TAG_TH_MAP
                tag_data = json.loads(data.decode("utf-8"))
                new_tags = []
                for tag_item in tag_data:
                    new_tags.append(list(tag_item))
                    orig_name = tag_item[0]
                    if orig_name in DEF_TAG_TH_MAP:
                        th_name, th_desc = DEF_TAG_TH_MAP[orig_name]
                        new_tags[-1][0] = th_name
                        new_tags[-1][3] = th_desc
                        if th_name != orig_name:
                            # Also keep original tag name alias with Thai description for any unmigrated entries
                            alias_item = list(tag_item)
                            alias_item[3] = th_desc
                            new_tags.append(alias_item)
                z_out.writestr(filename, json.dumps(new_tags, ensure_ascii=False))

            else:
                # Copy other files (tag_bank, css, images, etc.) verbatim
                z_out.writestr(item, data)

    return str(out_path)
