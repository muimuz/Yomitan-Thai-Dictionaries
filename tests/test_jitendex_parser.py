from src.yomitan_tool.parsers.jitendex import (
    extract_jitendex_translatables,
    inject_jitendex_translations,
    extract_jitendex_full_translatables,
    rebuild_jitendex_full_entry,
)

SAMPLE_JITENDEX = [
    "握る",
    "にぎる",
    "★",
    "v5",
    200,
    [
        {
            "type": "structured-content",
            "content": [
                {
                    "tag": "ul",
                    "lang": "ja",
                    "data": {"content": "sense-groups"},
                    "content": {
                        "tag": "li",
                        "data": {"content": "sense-group"},
                        "content": [
                            {
                                "tag": "span",
                                "title": "Godan verb with 'ru' ending",
                                "data": {"class": "tag", "code": "v5r", "content": "part-of-speech-info"},
                                "content": "5-dan"
                            },
                            {
                                "tag": "div",
                                "data": {"content": "sense"},
                                "content": [
                                    {
                                        "tag": "ul",
                                        "data": {"content": "glossary"},
                                        "content": [
                                            {"tag": "li", "content": "to hold; to grip; to grasp"},
                                            {"tag": "li", "content": "to mold sushi"}
                                        ]
                                    }
                                ]
                            }
                        ]
                    }
                }
            ]
        }
    ]
]

def test_extract_translatables():
    extracted = extract_jitendex_translatables(SAMPLE_JITENDEX)
    assert extracted["term"] == "握る"
    assert extracted["reading"] == "にぎる"
    assert len(extracted["glossaries"]) == 2
    assert extracted["glossaries"][0]["text"] == "to hold; to grip; to grasp"
    assert extracted["glossaries"][1]["text"] == "to mold sushi"

def test_inject_translations():
    extracted = extract_jitendex_translatables(SAMPLE_JITENDEX)
    translations = {
        extracted["glossaries"][0]["id"]: "จับ; กำ; ยึดไว้",
        extracted["glossaries"][1]["id"]: "ปั้น (ซูชิ)"
    }
    rebuilt = inject_jitendex_translations(SAMPLE_JITENDEX, translations)
    # Check that structure is preserved
    sc = rebuilt[5][0]["content"][0]["content"]["content"]
    glossary_items = sc[1]["content"][0]["content"]
    assert glossary_items[0]["content"] == "จับ; กำ; ยึดไว้"
    assert glossary_items[1]["content"] == "ปั้น (ซูชิ)"
    assert sc[0]["title"] == "Godan verb with 'ru' ending"  # metadata untouched

def test_extract_plain_string_definitions():
    plain_entry = ["本", "ほん", "", "", 0, ["book", "volume"]]
    extracted = extract_jitendex_translatables(plain_entry)
    assert extracted["term"] == "本"
    assert len(extracted["glossaries"]) == 2
    assert extracted["glossaries"][0]["text"] == "book"

    rebuilt = inject_jitendex_translations(plain_entry, {
        extracted["glossaries"][0]["id"]: "หนังสือ",
        extracted["glossaries"][1]["id"]: "เล่ม"
    })
    assert rebuilt[5] == ["หนังสือ", "เล่ม"]


def test_full_extract_and_rebuild():
    extracted = extract_jitendex_full_translatables(SAMPLE_JITENDEX)
    assert extracted["term"] == "握る"
    assert extracted["pos"] == ["v5r"]
    assert extracted["g"] == ["to hold; to grip; to grasp", "to mold sushi"]

    rebuilt = rebuild_jitendex_full_entry(
        SAMPLE_JITENDEX,
        {"g_th": ["จับ; กำ; ยึดไว้", "ปั้น (ซูชิ)"]},
    )
    sc = rebuilt[5][0]["content"][0]["content"]["content"]
    assert sc[0]["content"] == "กริยากลุ่ม 1 (รุ)"
    assert sc[1]["content"][0]["content"][0]["content"] == "จับ; กำ; ยึดไว้"
    assert sc[1]["content"][0]["content"][1]["content"] == "ปั้น (ซูชิ)"

