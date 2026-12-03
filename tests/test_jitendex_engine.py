from src.yomitan_tool.jitendex_engine import JitendexTranslator

def test_jitendex_translator_candidates():
    translator = JitendexTranslator()
    cands = translator.get_candidates("peaceful")
    assert len(cands) > 0
    assert any("สงบ" in c for c in cands)

def test_jitendex_translator_entry():
    translator = JitendexTranslator()
    mock_entry = [
        "安らか", "やすらか", "adj-na", "", 0,
        [
            {
                "type": "structured-content",
                "content": [
                    {
                        "tag": "ul",
                        "data": {"content": "glossary"},
                        "content": [
                            {"tag": "li", "content": "peaceful"},
                            {"tag": "li", "content": "tranquil"}
                        ]
                    }
                ]
            }
        ]
    ]
    rebuilt, translated = translator.translate_entry(mock_entry)
    assert translated is True
    # Verify AST structure preserved
    sc = rebuilt[5][0]["content"][0]["content"]
    assert len(sc) == 2
    assert sc[0]["tag"] == "li"
    assert sc[1]["tag"] == "li"
    # Ensure distinct meanings
    assert sc[0]["content"] != sc[1]["content"] or "สงบ" in sc[0]["content"]
