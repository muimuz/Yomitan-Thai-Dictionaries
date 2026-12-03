import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional

# 124 specialized / rare kanji translations
EXPLICIT_KANJI_MAP: Dict[str, List[str]] = {
    "葵": ["ดอกชบาญี่ปุ่น (ฮอลลีฮ็อก)", "ดอกอาโออิ"],
    "鰍": ["ปลาบูลเฮด", "ปลาดุกแม่น้ำ"],
    "葛": ["ต้นคุดซึ", "แป้งเท้ายายม่อม"],
    "鰹": ["ปลาคัตสึโอะ", "ปลาโอแถบ"],
    "菊": ["ดอกเบญจมาศ"],
    "灸": ["การรมยา (การแพทย์แผนโบราณ)", "การตักเตือนสั่งสอน"],
    "桐": ["ต้นคิริ (พอโลเนีย)"],
    "硯": ["แท่นฝนหมึก"],
    "酵": ["การหมัก", "เชื้อยีสต์", "เอนไซม์"],
    "鷺": ["นกกระสา", "นกยาง"],
    "儒": ["ลัทธิขงจื๊อ", "นักปราชญ์"],
    "杉": ["ต้นสนซีดาร์", "สนซูกิ"],
    "蝉": ["จักจั่น"],
    "紬": ["ผ้าไหมปอนจี (ผ้าไหมทอมือเนื้อหยาบ)"],
    "菟": ["ต้นฝอยทอง (พืชกาฝาก)"],
    "奈": ["จังหวัดนารา", "อะไร", "ไฉน"],
    "那": ["อะไร", "อันใด"],
    "尼": ["แม่ชี", "ภิกษุณี"],
    "韮": ["ต้นกุยช่าย", "ต้นกระเทียม"],
    "巴": ["ลวดลายโทโมเอะ (ลายหยดน้ำหมุน)"],
    "柚": ["ส้มยูซุ", "ส้มซ่า"],
    "莱": ["วัชพืช", "ผักป่า"],
    "佻": ["ความเหลาะแหละ", "ความเบาปัญญา"],
    "儺": ["พิธีขับไล่ภูตผี (เซ็ตสึบุน)"],
    "彿": ["สลัว", "เลือนราง", "คล้ายคลึง"],
    "憖": ["โดยไม่ยั้งคิด", "พลั้งเผลอ"],
    "棧": ["ไม้ขวาง", "คานรองรับ"],
    "棗": ["พุทราจีน"],
    "瀝": ["การหยดลงมา", "หยาดหยด"],
    "疔": ["ฝีฝักบัว", "แผลเปื่อย"],
    "疽": ["ฝีมีหนอง", "แผลเน่าเปื่อย"],
    "瘻": ["รูทวารเทียม", "แผลเรื้อรัง"],
    "筧": ["ท่อส่งน้ำไม้ไผ่", "รางน้ำ"],
    "粐": ["รำข้าว"],
    "絎": ["การสอยผ้า", "การเย็บซ่อนด้าย"],
    "緞": ["ผ้าต่วน", "ผ้าดามัสก์"],
    "舅": ["พ่อตา", "พ่อสามี"],
    "莵": ["ต้นฝอยทอง"],
    "葹": ["ต้นกระชับ (พืชสมุนไพร)"],
    "蒡": ["รากโกโบ (เบอร์ด็อก)"],
    "蕀": ["พืชสมุนไพรตระกูลพญาไร้ใบ"],
    "薺": ["แห้วจีน", "ผักเบี้ย"],
    "蘿": ["เถาวัลย์", "ต้นไอวี่"],
    "蜩": ["จักจั่นฮิกุราชิ (จักจั่นเสียงใส)"],
    "蠖": ["หนอนคืบ"],
    "袙": ["ผ้าคาดศีรษะของนักรบ"],
    "褌": ["ผ้าเตี่ยว (ฟุนโดชิ)"],
    "讒": ["การใส่ร้ายป้ายสี", "การหมิ่นประมาท"],
    "鉞": ["ขวานศึกโบราณ"],
    "餃": ["เกี๊ยวซ่า"],
    "饅": ["ขนมมันจู (ซาลาเปาไส้ถั่วแดง)"],
    "髣": ["รางๆ", "คลับคล้ายคลับคลา"],
    "髴": ["สลัว", "เลือนราง"],
    "鮑": ["หอยเป๋าฮื้อ"],
    "鰌": ["ปลาโดโจ (ปลากัดโคลน)"],
    "鴃": ["นกเสือชีวา (นกชไรค์)"],
    "鵙": ["นกเสือชีวา"],
    "黐": ["กาวดักนก (ยางเหนียว)"],
    "黥": ["การสักลงโทษบนใบหน้า (การลงทัณฑ์โบราณ)"],
    "傽": ["ตกใจขวัญผวา", "หวาดกลัว"],
    "卌": ["สี่สิบ (40)"],
    "哪": ["ที่ไหน", "อันไหน", "อย่างไร"],
    "妳": ["เธอ (สรรพนามแทนผู้หญิง)"],
    "揥": ["ไม้เกาหลัง"],
    "晗": ["ช่วงเวลาก่อนรุ่งสาง"],
    "杇": ["ผลปีแป่ (โลควอท)"],
    "桄": ["ต้นตาว", "ต้นตาลกิ่ง"],
    "梖": ["ต้นตาล"],
    "梜": ["ตะเกียบ"],
    "椵": ["ส้มโอ", "ขื่อคา"],
    "樲": ["พุทราป่า"],
    "氬": ["แก๊สอาร์กอน (ธาตุที่ 18)"],
    "炔": ["สารอะเซทิลีน"],
    "狉": ["ลูกสุนัขจิ้งจอก"],
    "珷": ["หินคล้ายหยก"],
    "瘜": ["ติ่งเนื้อ"],
    "睅": ["ตาโต", "ตาโปน"],
    "睟": ["สายตากระจ่างใส"],
    "砮": ["หัวลูกศรหิน"],
    "硒": ["ธาตุซีลีเนียม (ธาตุที่ 34)"],
    "耞": ["ไม้ตีข้าว"],
    "苷": ["ชะเอมเทศ", "สารไกลโคไซด์"],
    "苽": ["ข้าวป่าจีน", "ต้นกก"],
    "荽": ["ผักชี"],
    "莜": ["ข้าวโอ๊ตเปลือย"],
    "萕": ["ผักเบี้ยแห้ว"],
    "蒽": ["สารแอนทราซีน (ไฮโดรคาร์บอน)"],
    "蓪": ["ต้นกระดาษไข"],
    "蔞": ["ต้นโกฐจุฬาลัมพา"],
    "藿": ["ต้นโหระพาจีน", "สมุนไพรเบโทนี"],
    "蘺": ["สาหร่ายผมนาง"],
    "蟿": ["ตั๊กแตนตำข้าวสายพันธุ์จีน"],
    "豗": ["เสียงอึกทึกครึกโครม"],
    "釓": ["แกโดลิเนียม (ธาตุที่ 64)"],
    "釔": ["อิตเทรียม (ธาตุที่ 39)"],
    "釹": ["นีโอไดเมียม (ธาตุที่ 60)"],
    "鈁": ["แฟรนเซียม (ธาตุที่ 87)"],
    "鈥": ["โฮลเมียม (ธาตุที่ 67)"],
    "鈮": ["ไนโอเบียม (ธาตุที่ 41)"],
    "鈳": ["โคลัมเบียม (ชื่อเก่าของไนโอเบียม)"],
    "鈹": ["เบริลเลียม (ธาตุที่ 4)"],
    "銥": ["อิริเดียม (ธาตุที่ 77)"],
    "銻": ["พลวง (แอนติโมนี, ธาตุที่ 51)"],
    "鋍": ["เบริลเลียม (ชื่อโบราณ)"],
    "錷": ["แกโดลิเนียม (รูปโบราณ)"],
    "鎶": ["โคลัมเบียม (รูปโบราณ)"],
    "鏷": ["โพรแทกทิเนียม (ธาตุที่ 91)"],
    "鐿": ["อิตเทอร์เบียม (ธาตุที่ 70)"],
    "鑭": ["แลนทานัม (ธาตุที่ 57)"],
    "韠": ["สนับเข่าหนัง"],
    "鬁": ["โรคกลากเกลื้อนบนศีรษะ"],
    "鮀": ["ปลาช่อนทราย"],
    "鮦": ["ปลาช่อน"],
    "鯧": ["ปลาจะละเม็ด"],
    "鯸": ["ปลาปักเป้า"],
    "鯺": ["ปลาปักเป้า"],
    "鰋": ["ปลาดุกยุโรป"],
    "鵷": ["เพื่อนร่วมงาน", "นกหงส์โบราณ"],
    "鶍": ["นกปากไขว้"],
    "黤": ["สีน้ำเงินแกมดำ"],
    "鼚": ["เสียงรัวกลอง"],
    "齳": ["ไม่มีฟัน", "ฟันหลอ"],
    "卺": ["จอกสุรามงคลสมรส"],
    "轊": ["ปลายเพลาเกวียน"]
}

SPECIAL_PATTERNS = {
    "(kokuji)": "อักษรประดิษฐ์ในญี่ปุ่น (โคคุจิ)",
    "(ghost kanji)": "อักษรผี (คันจิที่ไม่ปรากฏที่มาแน่ชัด)",
    "(abbreviated form)": "รูปย่อ",
    "(used phonetically)": "ใช้แทนเสียง",
    "(cantonese) don't!": "อย่า (ภาษากวางตุ้ง)",
    "(nuptial) winecups": "จอกสุรามงคลสมรส",
    "sino-": "เกี่ยวกับจีน/อักษรจีน",
    "-fold": "เท่า (ทวีคูณ)",
    "-times": "ครั้ง",
    "-ization": "การทำให้เป็น...",
    "-proof": "ทนทาน/กัน...",
    "-ship": "ความเป็น...",
    "-ous": "เต็มไปด้วย...",
    "1%": "หนึ่งเปอร์เซ็นต์",
    "1.32 lb": "ชั่ง (ประมาณ 600 กรัม)",
    "10,000": "หนึ่งหมื่น",
    "0.1": "ศูนย์จุดหนึ่ง",
    "40": "สี่สิบ",
    "11am-1pm": "ยามมะเมีย (11:00-13:00)",
    "1-3pm": "ยามมะแม (13:00-15:00)",
    "3-5pm": "ยามวอก (15:00-17:00)",
    "5-7pm": "ยามระกา (17:00-19:00)",
    "7-9pm": "ยามจอ (19:00-21:00)",
    "9-11pm": "ยามกุน (21:00-23:00)",
    "11pm-1am": "ยามชวด (23:00-01:00)",
    "1-3am": "ยามฉลู (01:00-03:00)",
    "3-5am": "ยามขาล (03:00-05:00)",
    "5-7am": "ยามเถาะ (05:00-07:00)",
    "7-9am": "ยามมะโรง (07:00-09:00)",
    "9-11am": "ยามมะเส็ง (09:00-11:00)",
    "10**8": "สิบยกกำลังแปด (ร้อยล้าน)",
    "10**12": "สิบยกกำลังสิบสอง (ล้านล้าน)",
    "10**16": "สิบยกกำลังสิบหก",
    "10**24": "สิบยกกำลังยี่สิบสี่",
    "10**28": "สิบยกกำลังยี่สิบแปด",
    "10**32": "สิบยกกำลังสามสิบสอง",
    "10**36": "สิบยกกำลังสามสิบหก",
    "10**40": "สิบยกกำลังสี่สิบ",
    "10**44": "สิบยกกำลังสี่สิบสี่",
}


class KanjidicEngine:
    def __init__(self, lexitron_path: str = "data/reference/lexitron_etlex.utf-8"):
        self.lexitron: Dict[str, List[str]] = {}
        if Path(lexitron_path).exists():
            self._load_lexitron(lexitron_path)

    def _load_lexitron(self, path: str):
        tree = ET.parse(path)
        root = tree.getroot()
        for doc in root.findall("Doc"):
            e = doc.find("esearch")
            t = doc.find("tentry")
            if e is not None and t is not None and e.text and t.text:
                k = e.text.strip().lower()
                clean_t = re.sub(r"\s*\(.*?\)", "", t.text).strip()
                meaning = clean_t if clean_t else t.text.strip()
                if k not in self.lexitron:
                    self.lexitron[k] = []
                if meaning not in self.lexitron[k]:
                    self.lexitron[k].append(meaning)
        
        # Add hyphen-stripped and space-split variants
        for k in list(self.lexitron.keys()):
            if "-" in k:
                self.lexitron[k.replace("-", "")] = self.lexitron[k]
                self.lexitron[k.replace("-", " ")] = self.lexitron[k]

    def _lemmatize(self, word: str) -> List[str]:
        w = word.strip().lower()
        cands = [w]
        if "-" in w:
            cands.append(w.replace("-", ""))
            cands.append(w.replace("-", " "))
        if w.endswith("s") and len(w) > 3:
            cands.append(w[:-1])
        if w.endswith("es") and len(w) > 4:
            cands.append(w[:-2])
        if w.endswith("ies") and len(w) > 4:
            cands.append(w[:-3] + "y")
        if w.endswith("ing") and len(w) > 4:
            cands.append(w[:-3])
            cands.append(w[:-3] + "e")
        if w.endswith("ed") and len(w) > 4:
            cands.append(w[:-2])
            cands.append(w[:-1])
        if w.endswith("ness") and len(w) > 5:
            cands.append(w[:-4])
        return cands

    def translate_gloss(self, gloss: str) -> Optional[str]:
        g = gloss.strip().lower()
        if not g:
            return None

        # Check special patterns
        if g in SPECIAL_PATTERNS:
            return SPECIAL_PATTERNS[g]

        # Radical patterns e.g. "three-stroke river radical (no. 47)"
        rad_match = re.search(r"radical\s*\(no\.\s*(\d+)\)", g)
        if rad_match:
            no = rad_match.group(1)
            return f"หมวดอักษรคันจิ (ลำดับที่ {no})"

        # Counter pattern e.g. "counter for vehicles"
        counter_match = re.match(r"counter for (.+)", g)
        if counter_match:
            target = counter_match.group(1)
            target_th = self.translate_gloss(target) or target
            return f"ลักษณนามนับ{target_th}"

        # Clean parenthetical notes
        clean = re.sub(r"\(.*?\)", "", g).strip()
        if not clean:
            clean = g

        if clean in SPECIAL_PATTERNS:
            return SPECIAL_PATTERNS[clean]

        # Exact and lemmatized lookups in Lexitron
        for cand in self._lemmatize(clean):
            if cand in self.lexitron and self.lexitron[cand]:
                return self.lexitron[cand][0]

        # Multi-word translation
        words = clean.split()
        if len(words) > 1:
            trans_words = []
            for w in words:
                found = False
                for cand in self._lemmatize(w):
                    if cand in self.lexitron and self.lexitron[cand]:
                        trans_words.append(self.lexitron[cand][0])
                        found = True
                        break
                if not found:
                    trans_words.append(w)
            return " ".join(trans_words)

        return None

    def translate_kanji_entry(self, kanji: str, meanings: List[str]) -> List[str]:
        # If explicit map contains kanji, prioritize it
        if kanji in EXPLICIT_KANJI_MAP:
            return EXPLICIT_KANJI_MAP[kanji]

        thai_meanings = []
        seen = set()

        for m in meanings:
            th = self.translate_gloss(m)
            if th and th not in seen:
                seen.add(th)
                thai_meanings.append(th)

        # Fallback to English meaning if no Thai translation produced
        if not thai_meanings:
            thai_meanings = meanings

        return thai_meanings
