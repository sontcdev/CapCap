"""Offline English pronunciation approximations for Vietnamese Piper voices."""

import re
from functools import lru_cache


APPROVED_WORDS = {
    "wanda": "oan đa",
    "thanos": "tha nốt",
    "vision": "vi giần",
    "ultron": "âu-tron",
}
KNOWN_PHRASES = {
    "doctor strange": "đóc tơ sờ trâyn giơ",
    "iron man": "ai ơn men",
    "spider-man": "xờ pai đờ men",
    "spider man": "xờ pai đờ men",
}

_TOKEN = re.compile(r"(?<!\w)[a-zA-Z]+(?:[-'’][a-zA-Z]+)*(?!\w)")
_VOWELS = {
    "aɪ": "ai", "aʊ": "ao", "eɪ": "ây", "oʊ": "âu", "ɔɪ": "oi",
    "i": "i", "ɪ": "i", "e": "ê", "ɛ": "e", "æ": "e",
    "ɑ": "a", "a": "a", "ɒ": "o", "ɔ": "o", "o": "ô",
    "ʊ": "u", "u": "u", "ʌ": "â", "ə": "ơ", "ɐ": "ơ",
    "ɜ": "ơ", "ɚ": "ơ", "ɝ": "ơ", "ᵻ": "i",
}
_ONSET = {
    "b": "b", "p": "p", "d": "đ", "t": "t", "k": "k", "ɡ": "g",
    "f": "ph", "v": "v", "θ": "th", "ð": "đ", "s": "x", "z": "d",
    "ʃ": "s", "ʒ": "gi", "tʃ": "ch", "dʒ": "gi", "ɹ": "r", "ɾ": "đ",
    "r": "r", "l": "l", "m": "m", "n": "n", "ŋ": "ng", "h": "h",
    "w": "u", "j": "y",
}
_CODA = {
    "m": "m", "n": "n", "ŋ": "ng", "p": "p", "b": "p", "t": "t",
    "d": "t", "k": "c", "ɡ": "c", "f": "p", "tʃ": "ch",
}
_PHONE = re.compile(r"aɪ|aʊ|eɪ|oʊ|ɔɪ|tʃ|dʒ|[^\s]")


@lru_cache(maxsize=4096)
def _english_phones(text: str) -> str:
    # Piper and eSpeak share process-global voice selection.
    from piper import voice as piper_voice

    with piper_voice._ESPEAK_PHONEMIZER_LOCK:
        if piper_voice._ESPEAK_PHONEMIZER is None:
            piper_voice._ESPEAK_PHONEMIZER = piper_voice.EspeakPhonemizer(
                piper_voice.ESPEAK_DATA_DIR
            )
        sentences = piper_voice._ESPEAK_PHONEMIZER.phonemize("en-us", text)
    return " ".join("".join(sentence) for sentence in sentences)


def _vietnamese_syllables(ipa: str) -> str:
    phones = _PHONE.findall(re.sub(r"[ˈˌː̃͡]", "", ipa))
    vowel_positions = [index for index, phone in enumerate(phones) if phone in _VOWELS]
    if not vowel_positions or any(p not in _VOWELS and p not in _ONSET for p in phones):
        return ""

    syllables = []
    start = 0
    for position, next_position in zip(vowel_positions, vowel_positions[1:] + [len(phones)]):
        if next_position == len(phones):
            end = next_position
        else:
            onset_length = 2 if phones[next_position - 2:next_position] == ["t", "ɹ"] else 1
            end = max(position + 1, next_position - onset_length)
        leading = phones[start:position]
        if leading[-2:] == ["t", "ɹ"]:
            onset = "tr"
        else:
            onset = _ONSET[leading[-1]] if leading else ""
            if len(leading) > 1 and leading[-1] in {"l", "ɹ", "r"}:
                onset = _ONSET[leading[-2]]
        if leading and leading[-1] == "w":
            onset = "qu"
        vowel = _VOWELS[phones[position]]
        trailing = phones[position + 1:end]
        if trailing and trailing[0] == "l":
            vowel = {"â": "âu", "a": "ao", "ơ": "âu"}.get(vowel, vowel)
        coda = next((_CODA[p] for p in trailing if p in _CODA), "")
        if onset == "g" and vowel[0] in "eiê":
            onset = "gh"
        if onset == "k" and vowel[0] not in "eiêy":
            onset = "c"
        syllables.append(onset + vowel + coda)
        start = end
    return " ".join(syllables)


def transliterate_english(text: str) -> str:
    from vietnormalizer.detector import is_vietnamese_word
    from vietnormalizer.transliterator import transliterate_word

    matches = list(_TOKEN.finditer(text))
    groups = []
    for match in matches:
        word = match.group()
        if is_vietnamese_word(word):
            continue
        if groups and text[groups[-1][-1].end():match.start()].isspace():
            groups[-1].append(match)
        else:
            groups.append([match])

    for group in reversed(groups):
        start, end = group[0].start(), group[-1].end()
        phrase = text[start:end]
        try:
            spoken = [_vietnamese_syllables(word) for word in _english_phones(phrase).split()]
        except (ImportError, AttributeError, RuntimeError, OSError):
            spoken = []
        replacement = (
            " ".join(spoken) if spoken and all(spoken)
            else " ".join(transliterate_word(match.group()) or match.group() for match in group)
        )
        text = text[:start] + replacement + text[end:]
    return text
