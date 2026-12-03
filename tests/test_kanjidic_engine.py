from src.yomitan_tool.kanjidic_engine import KanjidicEngine

def test_kanjidic_engine_explicit():
    engine = KanjidicEngine()
    th = engine.translate_kanji_entry("葵", ["hollyhock"])
    assert "ดอกชบาญี่ปุ่น (ฮอลลีฮ็อก)" in th or "ดอกอาโออิ" in th

def test_kanjidic_engine_special():
    engine = KanjidicEngine()
    assert engine.translate_gloss("(kokuji)") == "อักษรประดิษฐ์ในญี่ปุ่น (โคคุจิ)"
    assert "ลำดับที่ 47" in (engine.translate_gloss("river radical (no. 47)") or "")

def test_kanjidic_engine_elements():
    engine = KanjidicEngine()
    th = engine.translate_kanji_entry("氬", ["Argonium (element)"])
    assert "แก๊สอาร์กอน (ธาตุที่ 18)" in th
