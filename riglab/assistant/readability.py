"""Is a reply easy to read? Flesch-Kincaid grade level (US school grade). Simple view aims at a 10-12 year old,
which is about grade 5-7; tools/ai_scorecard.py fails a Simple view reply above MAX_GRADE."""
from __future__ import annotations

import re

MAX_GRADE = 8.0


def syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    return max(1, len(re.findall(r"[aeiouy]{1,2}", w)))


def grade(text: str) -> float | None:
    """Flesch-Kincaid grade of plain text (markdown, numbers and units are ignored)."""
    t = re.sub(r"[*_`#>]", " ", str(text or ""))
    t = re.sub(r"\(.*?\)", " ", t)                       # explanations in brackets don't count against it
    sentences = [s for s in re.split(r"[.!?\n]+", t) if re.search(r"[A-Za-z]", s)]
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z'-]*", t)]
    if not sentences or len(words) < 8:
        return None
    syl = sum(syllables(w) for w in words)
    return round(0.39 * len(words) / len(sentences) + 11.8 * syl / len(words) - 15.59, 1)


def easy_enough(text: str, max_grade: float = MAX_GRADE) -> bool:
    g = grade(text)
    return g is None or g <= max_grade
