"""Convert Uzbek text (old Latin or Cyrillic) to the new Uzbek Latin alphabet.

New alphabet rules: oʻ → ö, gʻ → ğ, sh → ş, ch → ç; ng stays as it is.
Cyrillic is converted straight into the new alphabet (ш → ş, ў → ö, ...).

The converter works on a list of text segments (e.g. the runs of one Word paragraph),
so a digraph split between two runs ("s" | "h") is still recognised and the
formatting of every run is kept.
"""

from __future__ import annotations

import re

# Marks people type for the ʻ in oʻ / gʻ. U+02BC (ʼ) is the tutuq belgisi and is not one of them.
OKINA_MARKS = frozenset("ʻ‘'`’´")
TUTUQ = "ʼ"

# URLs, e-mails and @mentions are copied as they are.
_PROTECTED_RE = re.compile(
    r"(?:https?://|www\.)\S+"
    r"|[\w.+-]+@[\w-]+(?:\.[\w-]+)+"
    r"|(?<!\w)@\w+"
)

_CYR_VOWELS = frozenset("аеёиоуэюяўАЕЁИОУЭЮЯЎ")
_CYR_SIGNS = frozenset("ъьЪЬ")
_CYR_IOTATED = frozenset("еёюяЕЁЮЯ")

# Cyrillic → new Latin. е, ц, ъ depend on context and are handled in code.
_CYR = {
    "а": "a", "б": "b", "в": "v", "г": "g", "ғ": "ğ", "д": "d", "ё": "yo", "ж": "j",
    "з": "z", "и": "i", "й": "y", "к": "k", "қ": "q", "л": "l", "м": "m", "н": "n",
    "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ў": "ö", "ф": "f",
    "х": "x", "ҳ": "h", "ч": "ç", "ш": "ş", "щ": "ş", "ы": "i", "ь": "", "э": "e",
    "ю": "yu", "я": "ya",
}
_CYR_ALL = frozenset(_CYR) | frozenset("ецъ")


def _is_cyr(ch: str) -> bool:
    return ch.lower() in _CYR_ALL


def _cased(out: str, src: str, prev: str, nxt: str) -> str:
    """Apply the case of the Cyrillic source letter to its Latin output."""
    if not out or not src.isupper():
        return out
    if len(out) == 1:
        return out.upper()
    # Multi-letter output (Я → Ya / YA): all caps when a neighbouring letter is a capital too.
    if (prev.isalpha() and prev.isupper()) or (nxt.isalpha() and nxt.isupper()):
        return out.upper()
    return out[0].upper() + out[1:]


def _cyr_letter(text: str, i: int) -> str:
    ch = text[i]
    low = ch.lower()
    prev = text[i - 1] if i > 0 else ""
    nxt = text[i + 1] if i + 1 < len(text) else ""
    word_start = not prev.isalpha()

    if low == "е":
        out = "ye" if word_start or prev in _CYR_VOWELS or prev in _CYR_SIGNS else "e"
    elif low == "ц":
        out = "ts" if not word_start and prev in _CYR_VOWELS else "s"
    elif low == "ъ":
        # Russian loans: объект → obyekt; Uzbek: маъно → maʼno.
        out = "" if nxt in _CYR_IOTATED else TUTUQ
    else:
        out = _CYR[low]
    return _cased(out, ch, prev, nxt)


def _latin_pair(text: str, i: int) -> str | None:
    """New letter for an old Latin digraph starting at i, or None."""
    if i + 1 >= len(text):
        return None
    a, b = text[i], text[i + 1]
    la, lb = a.lower(), b.lower()
    if lb == "h" and la in "sc":
        new = "ş" if la == "s" else "ç"
        return new.upper() if a.isupper() else new
    if b in OKINA_MARKS and la in "og":
        after = text[i + 2] if i + 2 < len(text) else ""
        # gʻ often ends a word (togʻ, bogʻ); oʻ practically never does, so a closing quote after o is left alone.
        if la == "o" and not after.isalpha():
            return None
        new = "ö" if la == "o" else "ğ"
        return new.upper() if a.isupper() else new
    return None


def convert_segments(segments: list[str]) -> list[str]:
    """Convert a list of adjacent text pieces, keeping the split between them.

    Output produced from a digraph goes to the segment where the digraph starts.
    """
    text = "".join(segments)
    if not text:
        return list(segments)

    owner: list[int] = []
    for idx, seg in enumerate(segments):
        owner.extend([idx] * len(seg))

    protected = [False] * len(text)
    for m in _PROTECTED_RE.finditer(text):
        for k in range(m.start(), m.end()):
            protected[k] = True

    out: list[list[str]] = [[] for _ in segments]
    i = 0
    while i < len(text):
        ch = text[i]
        dest = out[owner[i]]
        if protected[i]:
            dest.append(ch)
            i += 1
            continue
        if _is_cyr(ch):
            dest.append(_cyr_letter(text, i))
            i += 1
            continue
        pair = _latin_pair(text, i)
        if pair is not None:
            dest.append(pair)
            i += 2
            continue
        dest.append(ch)
        i += 1
    return ["".join(parts) for parts in out]


def convert(text: str) -> str:
    """Convert one string to the new alphabet."""
    return convert_segments([text])[0]


_WORD_RE = re.compile(r"[^\W_]+(?:[ʻʼ‘’'`´-][^\W_]+)*")
_SENTENCE_END_RE = re.compile(r"[.!?…]+(?=\s|$)")


def text_stats(text: str) -> dict[str, int]:
    """Characters, characters without spaces, words and sentences."""
    words = _WORD_RE.findall(text)
    sentences = [s for s in _SENTENCE_END_RE.split(text) if re.search(r"[^\W_]", s)]
    return {
        "chars": len(text),
        "chars_no_spaces": len(re.sub(r"\s", "", text)),
        "words": len(words),
        "sentences": len(sentences),
    }
