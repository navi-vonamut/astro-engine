# app/geo/cities.py

import json
import re
import unicodedata
from pathlib import Path
from typing import List, Dict

# Путь к JSON (генерируется скриптом выше)
DATA_PATH = Path(__file__).parent / "data" / "major_cities.json"
RU_NAMES_PATH = Path(__file__).parent / "data" / "city_names_ru.json"

# Кэш в оперативной памяти
_CITIES_CACHE: List[Dict] = []

_DIACRITIC_EN_OVERRIDES = {
    "Köln": "Cologne",
    "München": "Munich",
    "Wien": "Vienna",
}

_PHONETIC_DIGRAPHS = (
    ("shch", "щ"), ("sch", "ш"), ("zh", "ж"), ("kh", "х"), ("ts", "ц"),
    ("ch", "ч"), ("sh", "ш"), ("yu", "ю"), ("ya", "я"), ("ye", "е"),
    ("yo", "ё"), ("th", "т"), ("ph", "ф"), ("qu", "кв"), ("ck", "к"),
    ("oo", "у"), ("ee", "и"), ("ea", "и"), ("ai", "ай"), ("ei", "ей"),
    ("au", "ау"), ("ou", "оу"),
)
_PHONETIC_CHARS = {
    "a": "а", "b": "б", "c": "к", "d": "д", "e": "е", "f": "ф", "g": "г",
    "h": "х", "i": "и", "j": "дж", "k": "к", "l": "л", "m": "м", "n": "н",
    "o": "о", "p": "п", "q": "к", "r": "р", "s": "с", "t": "т", "u": "у",
    "v": "в", "w": "в", "x": "кс", "y": "й", "z": "з", "'": "", "’": "", "-": "-", " ": " ",
}


def _translit_fallback_ru(name: str) -> str:
    norm = "".join(
        ch for ch in unicodedata.normalize("NFKD", str(name or "")) if not unicodedata.combining(ch)
    ).strip()
    if not norm:
        return name
    words = norm.split(" ")
    out_words: List[str] = []
    for w in words:
        lw = w.lower()
        res: List[str] = []
        i = 0
        while i < len(lw):
            matched = False
            for dig, cyr in _PHONETIC_DIGRAPHS:
                if lw.startswith(dig, i):
                    res.append(cyr)
                    i += len(dig)
                    matched = True
                    break
            if not matched:
                ch = lw[i]
                if ch == "c" and i + 1 < len(lw) and lw[i + 1] in ("e", "i", "y"):
                    res.append("с")
                else:
                    res.append(_PHONETIC_CHARS.get(ch, ch))
                i += 1
        word_cyr = "".join(res)
        if word_cyr:
            word_cyr = word_cyr[0].upper() + word_cyr[1:]
        out_words.append(word_cyr)
    return re.sub(r"\s+", " ", " ".join(out_words)).strip() or name


def get_major_cities() -> List[Dict]:
    """
    Возвращает список городов из JSON с обогащением name_ru / name_en.
    Загружает файл один раз при первом вызове (Singleton pattern).
    """
    global _CITIES_CACHE
    
    if _CITIES_CACHE:
        return _CITIES_CACHE
    
    if not DATA_PATH.exists():
        print(f"WARNING: Файл городов не найден: {DATA_PATH}")
        return []
    
    ru_map: Dict[str, str] = {}
    if RU_NAMES_PATH.exists():
        try:
            with open(RU_NAMES_PATH, "r", encoding="utf-8") as rf:
                loaded_ru = json.load(rf)
                if isinstance(loaded_ru, dict):
                    ru_map = loaded_ru
        except Exception as e:
            print(f"WARNING: Ошибка чтения city_names_ru.json: {e}")

    try:
        with open(DATA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            enriched: List[Dict] = []
            for item in data:
                if not isinstance(item, dict):
                    continue
                c_copy = dict(item)
                raw_name = str(c_copy.get("name") or "")
                cc = str(c_copy.get("country") or "")
                ru_val = ru_map.get(f"{raw_name}|{cc}") or _translit_fallback_ru(raw_name)
                en_val = _DIACRITIC_EN_OVERRIDES.get(raw_name, raw_name)
                c_copy["name_ru"] = ru_val
                c_copy["name_en"] = en_val
                enriched.append(c_copy)
            _CITIES_CACHE = enriched
            return _CITIES_CACHE
    except Exception as e:
        print(f"ERROR: Ошибка чтения базы городов: {e}")
        return []