import re
import copy
from typing import Any, Dict, List, Optional, Set, Tuple
from src.yomitan_tool.kanjidic_engine import KanjidicEngine
from src.yomitan_tool.parsers.jitendex import extract_jitendex_translatables, inject_jitendex_translations


class JitendexTranslator:
    def __init__(self, kanjidic_engine: Optional[KanjidicEngine] = None):
        self.engine = kanjidic_engine or KanjidicEngine()

    def get_candidates(self, text: str) -> List[str]:
        """
        Get all candidate Thai translations for an English glossary text.
        """
        g = text.strip().lower()
        if not g:
            return []

        # Check special patterns
        spec = self.engine.translate_gloss(g)
        if spec:
            return [spec]

        clean = re.sub(r"\(.*?\)", "", g).strip()
        if not clean:
            clean = g

        candidates: List[str] = []
        for cand in self.engine._lemmatize(clean):
            if cand in self.engine.lexitron and self.engine.lexitron[cand]:
                for item in self.engine.lexitron[cand]:
                    if item not in candidates:
                        candidates.append(item)

        # Multi-word phrase handling
        words = clean.split()
        if not candidates and len(words) > 1:
            multi_options = []
            for w in words:
                w_cands = []
                for cand in self.engine._lemmatize(w):
                    if cand in self.engine.lexitron and self.engine.lexitron[cand]:
                        w_cands = self.engine.lexitron[cand]
                        break
                if w_cands:
                    multi_options.append(w_cands)
                else:
                    multi_options.append([w])

            if multi_options:
                primary = " ".join([opts[0] for opts in multi_options])
                candidates.append(primary)
                if any(len(opts) > 1 for opts in multi_options):
                    secondary = " ".join([opts[1] if len(opts) > 1 else opts[0] for opts in multi_options])
                    if secondary not in candidates:
                        candidates.append(secondary)

        return candidates

    def translate_entry(self, entry: List[Any]) -> Tuple[List[Any], bool]:
        """
        Translate a Jitendex entry with Japanese context and synonym deduplication.
        Returns: (rebuilt_entry, was_translated)
        """
        parsed = extract_jitendex_translatables(entry)
        glosses = parsed["glossaries"]
        if not glosses:
            return entry, False

        translations: Dict[str, str] = {}
        seen_in_entry: Set[str] = set()
        translated_any = False

        for g in glosses:
            gid = g["id"]
            text = g["text"]
            candidates = self.get_candidates(text)

            chosen = None
            if candidates:
                for cand in candidates:
                    if cand not in seen_in_entry:
                        chosen = cand
                        break
                if not chosen:
                    chosen = candidates[0]

            if chosen:
                seen_in_entry.add(chosen)
                translations[gid] = chosen
                translated_any = True

        if translated_any:
            rebuilt = inject_jitendex_translations(entry, translations)
            return rebuilt, True
        else:
            return entry, False
