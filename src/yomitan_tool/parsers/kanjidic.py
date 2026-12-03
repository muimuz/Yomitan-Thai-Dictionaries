from typing import Any, Dict, List
from src.yomitan_tool.parsers.bilingual import format_english_thai


def parse_kanjidic_entry(entry: List[Any]) -> Dict[str, Any]:
    """
    Parse a KANJIDIC kanji bank entry.
    Entry schema: [kanji, onyomi, kunyomi, tags, meanings, stats]
    """
    kanji = entry[0] if len(entry) > 0 else ""
    onyomi = entry[1] if len(entry) > 1 else ""
    kunyomi = entry[2] if len(entry) > 2 else ""
    tags = entry[3] if len(entry) > 3 else ""
    meanings = entry[4] if len(entry) > 4 else []
    stats = entry[5] if len(entry) > 5 else {}

    return {
        "kanji": kanji,
        "onyomi": onyomi,
        "kunyomi": kunyomi,
        "tags": tags,
        "meanings": meanings,
        "stats": stats,
    }


def rebuild_kanjidic_entry(entry: List[Any], thai_meanings: List[str]) -> List[Any]:
    """
    Rebuild a KANJIDIC entry with Thai meanings while preserving all readings and stats.
    """
    output_entry = list(entry)
    output_entry[4] = thai_meanings
    return output_entry


def format_bilingual_kanjidic_entry(source_entry: List[Any], translated_entry: List[Any]) -> List[Any]:
    """Render English and Thai glosses inline, pairing only equal-length lists.

    KANJIDIC meanings and the translated Thai glosses are not parallel lists:
    Thai entries may contain additional synonyms. If their lengths differ,
    preserve each group together on one line instead of guessing pairings.
    """
    output_entry = list(translated_entry)
    source_meanings = source_entry[4] if len(source_entry) > 4 else []
    translated_meanings = translated_entry[4] if len(translated_entry) > 4 else []

    if len(output_entry) > 4:
        english_values = source_meanings if isinstance(source_meanings, list) else []
        thai_values = translated_meanings if isinstance(translated_meanings, list) else []
        english = [str(value).strip() for value in english_values if str(value).strip()]
        thai = [str(value).strip() for value in thai_values if str(value).strip()]
        if english and thai and len(english) == len(thai):
            output_entry[4] = [
                format_english_thai(english_value, thai_value)
                for english_value, thai_value in zip(english, thai)
            ]
        elif english and thai:
            output_entry[4] = [
                f"English: {'; '.join(english)} - ไทย: {'; '.join(thai)}"
            ]
        else:
            output_entry[4] = english or thai

    return output_entry
