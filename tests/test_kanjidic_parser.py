from src.yomitan_tool.parsers.kanjidic import parse_kanjidic_entry, rebuild_kanjidic_entry

SAMPLE_KANJI = [
    "亜",
    "ア",
    "つ.ぐ",
    "jouyou",
    ["Asia", "rank next", "come after", "-ous"],
    {"grade": "8", "strokes": "7", "freq": "1509"}
]

def test_parse_and_rebuild_kanjidic():
    parsed = parse_kanjidic_entry(SAMPLE_KANJI)
    assert parsed["kanji"] == "亜"
    assert parsed["onyomi"] == "ア"
    assert parsed["kunyomi"] == "つ.ぐ"
    assert parsed["tags"] == "jouyou"
    assert parsed["meanings"] == ["Asia", "rank next", "come after", "-ous"]
    assert parsed["stats"]["strokes"] == "7"

    thai_meanings = ["เอเชีย", "อันดับถัดไป", "ตามหลัง"]
    rebuilt = rebuild_kanjidic_entry(SAMPLE_KANJI, thai_meanings)
    assert rebuilt[0] == "亜"
    assert rebuilt[1] == "ア"
    assert rebuilt[2] == "つ.ぐ"
    assert rebuilt[3] == "jouyou"
    assert rebuilt[4] == ["เอเชีย", "อันดับถัดไป", "ตามหลัง"]
    assert rebuilt[5] == {"grade": "8", "strokes": "7", "freq": "1509"}

def test_rebuild_kanjidic_empty_meanings():
    empty_entry = ["某", "ボウ", "それがし", "", [], {"strokes": "9"}]
    parsed = parse_kanjidic_entry(empty_entry)
    assert parsed["meanings"] == []
    rebuilt = rebuild_kanjidic_entry(empty_entry, ["บางคน", "นิรนาม"])
    assert rebuilt[4] == ["บางคน", "นิรนาม"]
