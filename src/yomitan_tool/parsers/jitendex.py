import copy
from typing import Any, Dict, List, Tuple
from src.yomitan_tool.jitendex_locale import localize_def_tags_str, localize_jitendex_metadata_in_place
from src.yomitan_tool.parsers.bilingual import format_english_thai


def _walk_ast_find_glossaries(node: Any, current_path: Tuple, glossaries: List[Dict[str, Any]], in_glossary: bool = False):
    """
    Recursively walk Yomitan structured content AST to find translatable glossary items.
    """
    if isinstance(node, dict):
        is_glossary = in_glossary
        data = node.get("data")
        if isinstance(data, dict) and data.get("content") == "glossary":
            is_glossary = True

        tag = node.get("tag")
        content = node.get("content")

        if is_glossary and tag == "li" and isinstance(content, str):
            g_id = f"g_{len(glossaries)}"
            glossaries.append({
                "id": g_id,
                "path": current_path + ("content",),
                "text": content
            })
            return

        # Traverse children in dictionary
        for k, v in node.items():
            if k == "content":
                _walk_ast_find_glossaries(v, current_path + (k,), glossaries, is_glossary)
            elif isinstance(v, (dict, list)):
                _walk_ast_find_glossaries(v, current_path + (k,), glossaries, False)

    elif isinstance(node, list):
        for idx, item in enumerate(node):
            _walk_ast_find_glossaries(item, current_path + (idx,), glossaries, in_glossary)


def extract_jitendex_translatables(entry: List[Any]) -> Dict[str, Any]:
    """
    Extract translatable glossary terms from Jitendex entry with Japanese context.
    """
    term = entry[0] if len(entry) > 0 else ""
    reading = entry[1] if len(entry) > 1 else ""
    definitions = entry[5] if len(entry) > 5 and isinstance(entry[5], list) else []

    glossaries: List[Dict[str, Any]] = []

    for def_idx, def_item in enumerate(definitions):
        if isinstance(def_item, str):
            g_id = f"g_{len(glossaries)}"
            glossaries.append({
                "id": g_id,
                "path": (5, def_idx),
                "text": def_item
            })
        elif isinstance(def_item, dict) and def_item.get("type") == "structured-content":
            _walk_ast_find_glossaries(def_item, (5, def_idx), glossaries, in_glossary=False)

    return {
        "term": term,
        "reading": reading,
        "glossaries": glossaries
    }


def inject_jitendex_translations(entry: List[Any], translations: Dict[str, str]) -> List[Any]:
    """
    Inject translated Thai texts into Jitendex entry using extracted glossary IDs.
    Preserves all AST node tags, attributes, classes, and structure.
    """
    extracted = extract_jitendex_translatables(entry)
    output_entry = copy.deepcopy(entry)

    for g in extracted["glossaries"]:
        gid = g["id"]
        if gid not in translations:
            continue
        th_text = translations[gid]
        path = g["path"]

        # Navigate and set value at path
        target = output_entry
        for step in path[:-1]:
            target = target[step]
        target[path[-1]] = th_text

    return output_entry


def _flatten_ja_text(node: Any) -> str:
    """Extract plain Japanese sentence text from an example-sentence-a AST node (ignoring <rt> furigana)."""
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        if node.get("tag") == "rt":
            return ""
        return _flatten_ja_text(node.get("content", ""))
    if isinstance(node, list):
        return "".join(_flatten_ja_text(item) for item in node)
    return ""


def _extract_li_str(li_node: Dict[str, Any]) -> str:
    content = li_node.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [x for x in content if isinstance(x, str)]
        return "".join(parts)
    return ""


def _set_li_str(li_node: Dict[str, Any], new_text: str) -> None:
    content = li_node.get("content")
    if isinstance(content, str):
        li_node["content"] = new_text
    elif isinstance(content, list):
        replaced = False
        new_list = []
        for x in content:
            if isinstance(x, str):
                if not replaced:
                    new_list.append(new_text)
                    replaced = True
            else:
                new_list.append(x)
        if not replaced:
            new_list.insert(0, new_text)
        li_node["content"] = new_list


def extract_jitendex_full_translatables(entry: List[Any]) -> Dict[str, Any]:
    """
    Extract all translatable fields from a Jitendex entry:
    - g: glossary <li> strings
    - ig: info-gloss-content strings
    - n: sense-note-content strings
    - xr: xref-glossary / antonym-glossary strings
    - ex: [{"ja": ..., "en": ...}] example sentence pairs
    """
    term = entry[0] if len(entry) > 0 else ""
    reading = entry[1] if len(entry) > 1 else ""
    seq = entry[6] if len(entry) > 6 else 0

    pos_list: List[str] = []
    g_list: List[str] = []
    ig_list: List[str] = []
    n_list: List[str] = []
    xr_list: List[str] = []
    ex_list: List[Dict[str, str]] = []

    def walk(node: Any):
        if isinstance(node, dict):
            d = node.get("data")
            if isinstance(d, dict):
                ctype = d.get("content")
                if ctype == "part-of-speech-info":
                    code = d.get("code", "")
                    if code and code not in pos_list:
                        pos_list.append(code)
                    return
                elif ctype == "glossary":
                    c = node.get("content")
                    if isinstance(c, dict) and c.get("tag") == "li":
                        txt = _extract_li_str(c)
                        if txt:
                            g_list.append(txt)
                    elif isinstance(c, list):
                        for item in c:
                            if isinstance(item, dict) and item.get("tag") == "li":
                                txt = _extract_li_str(item)
                                if txt:
                                    g_list.append(txt)
                    return
                elif ctype == "info-gloss-content":
                    txt = node.get("content")
                    if isinstance(txt, str) and txt:
                        ig_list.append(txt)
                    return
                elif ctype == "sense-note-content":
                    txt = node.get("content")
                    if isinstance(txt, str) and txt:
                        n_list.append(txt)
                    return
                elif ctype in ("xref-glossary", "antonym-glossary"):
                    txt = node.get("content")
                    if isinstance(txt, str) and txt:
                        xr_list.append(txt)
                    return
                elif ctype == "example-sentence":
                    c = node.get("content")
                    if isinstance(c, list) and len(c) >= 2:
                        ja_txt = _flatten_ja_text(c[0])
                        en_node = c[1].get("content") if isinstance(c[1], dict) else None
                        en_txt = en_node.get("content", "") if isinstance(en_node, dict) else ""
                        if isinstance(en_txt, str) and en_txt:
                            ex_list.append({"ja": ja_txt, "en": en_txt})
                    return

            for v in node.values():
                if isinstance(v, (dict, list)):
                    walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    if len(entry) > 5:
        walk(entry[5])

    res: Dict[str, Any] = {
        "seq": seq,
        "term": term,
        "reading": reading,
    }
    if pos_list:
        res["pos"] = pos_list
    if g_list:
        res["g"] = g_list
    if ig_list:
        res["ig"] = ig_list
    if n_list:
        res["n"] = n_list
    if xr_list:
        res["xr"] = xr_list
    if ex_list:
        res["ex"] = ex_list
    return res


def rebuild_jitendex_full_entry(entry: List[Any], trans: Dict[str, Any]) -> List[Any]:
    """
    Rebuild a Jitendex entry with full Thai translations for all open-set and closed-set fields.
    """
    out = copy.deepcopy(entry)
    if len(out) > 2 and isinstance(out[2], str):
        out[2] = localize_def_tags_str(out[2])

    if len(out) <= 5:
        return out

    localize_jitendex_metadata_in_place(out[5])

    g_iter = iter(trans.get("g_th", []))
    ig_iter = iter(trans.get("ig_th", []))
    n_iter = iter(trans.get("n_th", []))
    xr_iter = iter(trans.get("xr_th", []))
    ex_iter = iter(trans.get("ex_th", []))

    def walk_inject(node: Any):
        if isinstance(node, dict):
            d = node.get("data")
            if isinstance(d, dict):
                ctype = d.get("content")
                if ctype == "glossary":
                    c = node.get("content")
                    if isinstance(c, dict) and c.get("tag") == "li":
                        if _extract_li_str(c):
                            _set_li_str(c, next(g_iter))
                    elif isinstance(c, list):
                        for item in c:
                            if isinstance(item, dict) and item.get("tag") == "li":
                                if _extract_li_str(item):
                                    _set_li_str(item, next(g_iter))
                    return
                elif ctype == "info-gloss-content":
                    if isinstance(node.get("content"), str) and node["content"]:
                        node["content"] = next(ig_iter)
                    return
                elif ctype == "sense-note-content":
                    if isinstance(node.get("content"), str) and node["content"]:
                        node["content"] = next(n_iter)
                    return
                elif ctype in ("xref-glossary", "antonym-glossary"):
                    if isinstance(node.get("content"), str) and node["content"]:
                        node["content"] = next(xr_iter)
                    return
                elif ctype == "example-sentence":
                    c = node.get("content")
                    if isinstance(c, list) and len(c) >= 2:
                        en_node = c[1].get("content") if isinstance(c[1], dict) else None
                        if isinstance(en_node, dict) and isinstance(en_node.get("content"), str) and en_node["content"]:
                            en_node["content"] = next(ex_iter)
                            en_node["lang"] = "th"
                    return

            for v in node.values():
                if isinstance(v, (dict, list)):
                    walk_inject(v)
        elif isinstance(node, list):
            for item in node:
                walk_inject(item)

    walk_inject(out[5])
    return out


def format_bilingual_jitendex_entry(source_entry: List[Any], translated_entry: List[Any]) -> List[Any]:
    """Keep English Jitendex text and append its Thai translation for display."""
    out = copy.deepcopy(translated_entry)
    if len(source_entry) <= 5 or len(out) <= 5:
        return out

    source_fields = extract_jitendex_full_translatables(source_entry)
    translated_fields = extract_jitendex_full_translatables(translated_entry)
    source_iters = {
        field: iter(source_fields.get(field, []))
        for field in ("g", "ig", "n", "xr")
    }
    translated_iters = {
        field: iter(translated_fields.get(field, []))
        for field in ("g", "ig", "n", "xr")
    }
    source_examples = iter(source_fields.get("ex", []))
    translated_examples = iter(translated_fields.get("ex", []))

    source_example_nodes: List[Dict[str, Any]] = []

    def collect_examples(node: Any) -> None:
        if isinstance(node, dict):
            data = node.get("data")
            if isinstance(data, dict) and data.get("content") == "example-sentence":
                source_example_nodes.append(node)
                return
            for value in node.values():
                if isinstance(value, (dict, list)):
                    collect_examples(value)
        elif isinstance(node, list):
            for value in node:
                collect_examples(value)

    collect_examples(source_entry[5])
    source_example_nodes = iter(source_example_nodes)

    def next_pair(field: str) -> str:
        return format_english_thai(
            next(source_iters[field], None),
            next(translated_iters[field], None),
        )

    def example_translation(node: Dict[str, Any]) -> None:
        source_node = next(source_example_nodes, None)
        source_example = next(source_examples, None)
        translated_example = next(translated_examples, None)
        thai = translated_example.get("en") if isinstance(translated_example, dict) else None

        content = node.get("content")
        source_content = source_node.get("content") if isinstance(source_node, dict) else None
        if not isinstance(content, list) or not isinstance(source_content, list):
            return

        def sentence_b_index(items: List[Any]) -> int | None:
            for index, item in enumerate(items):
                data = item.get("data") if isinstance(item, dict) else None
                if isinstance(data, dict) and data.get("content") == "example-sentence-b":
                    return index
            return None

        output_index = sentence_b_index(content)
        source_index = sentence_b_index(source_content)
        if output_index is None or source_index is None:
            return

        source_sentence_b = copy.deepcopy(source_content[source_index])
        content[output_index] = source_sentence_b
        english = source_example.get("en") if isinstance(source_example, dict) else None
        if not isinstance(thai, str) or not thai.strip() or thai == english:
            return

        thai_sentence_b = copy.deepcopy(source_sentence_b)
        thai_sentence_b["content"] = {
            "tag": "span",
            "lang": "th",
            "content": thai,
        }
        content.insert(output_index + 1, thai_sentence_b)

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            data = node.get("data")
            if isinstance(data, dict):
                content_type = data.get("content")
                if content_type == "glossary":
                    content = node.get("content")
                    items = [content] if isinstance(content, dict) else content if isinstance(content, list) else []
                    for item in items:
                        if isinstance(item, dict) and item.get("tag") == "li" and _extract_li_str(item):
                            _set_li_str(item, next_pair("g"))
                    return
                if content_type in ("info-gloss-content", "sense-note-content", "xref-glossary", "antonym-glossary"):
                    field = {
                        "info-gloss-content": "ig",
                        "sense-note-content": "n",
                        "xref-glossary": "xr",
                        "antonym-glossary": "xr",
                    }[content_type]
                    if isinstance(node.get("content"), str) and node["content"]:
                        node["content"] = next_pair(field)
                    return
                if content_type == "example-sentence":
                    example_translation(node)
                    return

            for value in node.values():
                if isinstance(value, (dict, list)):
                    walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    # Some older Jitendex entries store plain string definitions rather than AST glossaries.
    source_definitions = source_entry[5]
    translated_definitions = out[5]
    if isinstance(source_definitions, list) and isinstance(translated_definitions, list):
        for index, (source_definition, translated_definition) in enumerate(zip(source_definitions, translated_definitions)):
            if isinstance(source_definition, str) and isinstance(translated_definition, str):
                translated_definitions[index] = format_english_thai(source_definition, translated_definition)

    walk(out[5])
    return out
