import re
from typing import Any, Dict, List
from src.yomitan_tool.parsers.bilingual import format_english_thai


def parse_dojg_entry(entry: List[Any]) -> Dict[str, Any]:
    """
    Parse a DOJG term bank entry into structured fields.
    Entry schema: [term, reading, definition_tags, rules, score, [raw_text]]
    """
    term = entry[0]
    reading = entry[1]
    raw_text = entry[5][0] if len(entry) > 5 and entry[5] else ""

    headword = term
    category = ""
    lines = raw_text.splitlines()

    # Parse header: "文法項目 | <headword> | <category>"
    for line in lines:
        if "文法項目" in line and "|" in line:
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 2:
                headword = parts[1]
            if len(parts) >= 3:
                category = parts[2]
            break

    # Split into sections by known markers
    # Markers: [解説], [意味], [接続], [例文A], [例文B]
    section_patterns = r"(\[(?:解説|意味|接続|例文A|例文B)\])"
    tokens = re.split(section_patterns, raw_text)

    sections: Dict[str, str] = {}
    current_sec = "header"
    sections[current_sec] = tokens[0]

    for i in range(1, len(tokens), 2):
        sec_name = tokens[i].strip("[]")
        sec_content = tokens[i + 1] if i + 1 < len(tokens) else ""
        sections[sec_name] = sec_content

    explanation = sections.get("解説", "").strip()
    meaning = sections.get("意味", "").strip()
    connection = sections.get("接続", "").strip()

    # Parse examples in [例文A] and [例文B]
    examples = []
    for sec_tag in ["例文A", "例文B"]:
        if sec_tag not in sections:
            continue
        content = sections[sec_tag].strip()
        # Parse example pairs: Japanese sentence followed by English translation
        ex_lines = [l.strip() for l in content.splitlines() if l.strip()]
        idx = 0
        while idx < len(ex_lines):
            line_ja = ex_lines[idx]
            line_en = ex_lines[idx + 1] if idx + 1 < len(ex_lines) else ""
            examples.append({
                "section": sec_tag,
                "ja": line_ja,
                "en": line_en
            })
            idx += 2

    return {
        "term": term,
        "reading": reading,
        "headword": headword,
        "category": category,
        "explanation": explanation,
        "meaning": meaning,
        "connection": connection,
        "examples": examples,
        "raw_text": raw_text
    }


def rebuild_dojg_entry(entry: List[Any], translated_data: Dict[str, Any]) -> List[Any]:
    """
    Rebuild a DOJG entry injecting Thai translations while keeping Japanese parts intact.
    translated_data keys:
        - explanation_th (str)
        - meaning_th (str)
        - connection_th (str, optional)
        - examples_th (List[str], parallel to parsed examples)
    """
    parsed = parse_dojg_entry(entry)
    output_entry = list(entry)

    headword = parsed["headword"]
    category = parsed["category"]

    header_line = f"文法項目 | {headword}  | {category} "
    parts = [header_line]

    expl_th = translated_data.get("explanation_th", parsed["explanation"])
    parts.append(f" [解説] \n  {expl_th} \n")

    meaning_th = translated_data.get("meaning_th", parsed["meaning"])
    parts.append(f" [意味]\n {meaning_th} \n")

    if parsed["connection"] or translated_data.get("connection_th"):
        conn_th = translated_data.get("connection_th", parsed["connection"])
        parts.append(f" [接続]\n {conn_th} \n")

    examples_th = translated_data.get("examples_th", [])
    
    # Rebuild 例文A and 例文B
    sec_examples: Dict[str, List[str]] = {"例文A": [], "例文B": []}
    for idx, ex in enumerate(parsed["examples"]):
        sec = ex["section"]
        ja_line = ex["ja"]
        if idx >= len(examples_th):
            raise ValueError(
                f"DOJG entry '{headword}' has {len(parsed['examples'])} examples, "
                f"but only {len(examples_th)} translations provided! Missing translation for: {ja_line}"
            )
        th_line = examples_th[idx]
        sec_examples[sec].append(f" {ja_line}\n {th_line}\n")

    for sec in ["例文A", "例文B"]:
        if sec_examples[sec]:
            joined = "\n".join(sec_examples[sec])
            parts.append(f" [{sec}] \n{joined}")

    rebuilt_text = "\n".join(parts)
    output_entry[5] = [rebuilt_text]
    return output_entry


def format_bilingual_dojg_entry(source_entry: List[Any], translated_entry: List[Any]) -> List[Any]:
    """Render DOJG English and Thai explanations on separate lines, retaining Japanese examples."""
    source = parse_dojg_entry(source_entry)
    translated = parse_dojg_entry(translated_entry)
    output_entry = list(translated_entry)

    parts = [f"文法項目 | {source['headword']} | {source['category']}"]
    for section, key in (("解説", "explanation"), ("意味", "meaning")):
        english = source[key]
        thai = translated[key]
        if english or thai:
            parts.append(f" [{section}]\n  {format_english_thai(english, thai, separator=chr(10) + '  ')}\n")

    if source["connection"] or translated["connection"]:
        parts.append(
            " [接続]\n  "
            + format_english_thai(source["connection"], translated["connection"], separator="\n\n  ")
            + "\n"
        )

    translated_examples = translated["examples"]
    sections: Dict[str, List[str]] = {"例文A": [], "例文B": []}
    for index, example in enumerate(source["examples"]):
        thai = translated_examples[index]["en"] if index < len(translated_examples) else ""
        english_and_thai = format_english_thai(example["en"], thai)
        sections[example["section"]].append(f" {example['ja']}\n {english_and_thai}\n")

    for section in ("例文A", "例文B"):
        if sections[section]:
            parts.append(f" [{section}]\n" + "\n".join(sections[section]))

    output_entry[5] = ["\n".join(parts)]
    return output_entry
