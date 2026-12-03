from src.yomitan_tool.parsers.dojg import parse_dojg_entry, rebuild_dojg_entry

SAMPLE_DOJG = [
    "くらい",
    "くらい",
    "",
    "",
    0,
    [
        "文法項目 | くらい  | 基本 \n [解説] \n  Approximate quantity or extent. \n\n [意味]\n Approximately; about \n\n [例文A] \n (ks).　東京からサンフランシスコまで飛行機で九時間くらいかかる・かかります。\n It's about nine hours by plane from Tokyo to San Francisco.\n \n \n[例文B]\n (a).　A:その車はいくらぐらいでしたか。  B:百五十万円くらいでした。\n A: About how much was that car?    B: It was about 1,500,000 yen.\n"
    ]
]

def test_parse_dojg_entry():
    parsed = parse_dojg_entry(SAMPLE_DOJG)
    assert parsed["headword"] == "くらい"
    assert parsed["category"] == "基本"
    assert "Approximate quantity" in parsed["explanation"]
    assert "Approximately; about" in parsed["meaning"]
    assert len(parsed["examples"]) == 2
    assert parsed["examples"][0]["section"] == "例文A"
    assert "(ks)." in parsed["examples"][0]["ja"]
    assert "San Francisco" in parsed["examples"][0]["en"]
    assert "(a)." in parsed["examples"][1]["ja"]
    assert "1,500,000 yen" in parsed["examples"][1]["en"]

def test_rebuild_dojg_entry():
    parsed = parse_dojg_entry(SAMPLE_DOJG)
    translated_data = {
        "explanation_th": "ปริมาณหรือขอบเขตโดยประมาณ",
        "meaning_th": "ประมาณ; ราวๆ",
        "examples_th": [
            "(ks).　ใช้เวลาเดินทางโดยเครื่องบินจากโตเกียวถึงซานฟรานซิสโกประมาณ 9 ชั่วโมง",
            "(a).　A: รถคันนั้นราคาประมาณเท่าไหร่ครับ?    B: ประมาณหนึ่งล้านห้าแสนเยนครับ"
        ]
    }
    rebuilt = rebuild_dojg_entry(SAMPLE_DOJG, translated_data)
    text = rebuilt[5][0]
    assert "ปริมาณหรือขอบเขตโดยประมาณ" in text
    assert "ประมาณ; ราวๆ" in text
    # Ensure Japanese source sentences are strictly preserved!
    assert "東京からサンフランシスコまで飛行機で九時間くらいかかる・かかります。" in text
    assert "A:その車はいくらぐらいでしたか。" in text
    # Ensure Thai translations are inserted
    assert "ใช้เวลาเดินทางโดยเครื่องบินจากโตเกียวถึงซานฟรานซิสโกประมาณ 9 ชั่วโมง" in text
    assert "หนึ่งล้านห้าแสนเยน" in text
