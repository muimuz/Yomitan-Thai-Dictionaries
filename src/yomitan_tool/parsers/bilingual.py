from typing import Any


def format_english_thai(english: Any, thai: Any, separator: str = " - ") -> str:
    """Put an English value before its Thai translation, preserving either value when unmatched."""
    en = english.strip() if isinstance(english, str) else ""
    th = thai.strip() if isinstance(thai, str) else ""

    if en and th:
        if en == th:
            return en
        return f"{en}{separator}{th}"
    return en or th


def format_english_thai_list(english: Any, thai: Any, separator: str = " - ") -> list[str]:
    """Pair two parallel lists while retaining any unmatched source or translation values."""
    en_values = english if isinstance(english, list) else []
    th_values = thai if isinstance(thai, list) else []
    length = max(len(en_values), len(th_values))
    return [
        format_english_thai(
            en_values[index] if index < len(en_values) else None,
            th_values[index] if index < len(th_values) else None,
            separator,
        )
        for index in range(length)
    ]
