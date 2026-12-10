"""Port of the npm `slugify` package (default options) used by the old service."""
import re
import unicodedata

# subset of slugify's charmap.json; latin letters not listed here fall back to
# their NFKD base letter, which matches the charmap for those ranges
CHAR_MAP = {
    "$": "dollar", "%": "percent", "&": "and", "<": "less", ">": "greater", "|": "or",
    "¢": "cent", "£": "pound", "¤": "currency", "¥": "yen", "©": "(c)", "ª": "a",
    "®": "(r)", "º": "o", "Æ": "AE", "Ð": "D", "Ø": "O", "Þ": "TH", "ß": "ss",
    "æ": "ae", "ð": "d", "ø": "o", "þ": "th", "Đ": "DJ", "đ": "dj", "Ħ": "H", "ħ": "h",
    "ı": "i", "Ĳ": "IJ", "ĳ": "ij", "ĸ": "k", "Ŀ": "L", "ŀ": "l", "Ł": "L", "ł": "l",
    "ŉ": "n", "Ŋ": "N", "ŋ": "n", "Œ": "OE", "œ": "oe", "Ŧ": "T", "ŧ": "t", "ſ": "s",
    "‘": "'", "’": "'", "‚": "'", "“": '"', "”": '"', "„": '"', "†": "+", "•": "*",
    "…": "...", "–": "-", "—": "-",
    "₠": "ecu", "₢": "cruzeiro", "₣": "french franc", "₤": "lira", "₥": "mill",
    "₦": "naira", "₧": "peseta", "₨": "rupee", "₩": "won", "₪": "new shequel",
    "₫": "dong", "€": "euro", "₭": "kip", "₮": "tugrik", "₯": "drachma", "₰": "penny",
    "₱": "peso", "₲": "guarani", "₳": "austral", "₴": "hryvnia", "₵": "cedi",
    "₸": "kazakhstani tenge", "₹": "indian rupee", "₺": "turkish lira", "₼": "manat",
    "₽": "russian ruble", "₾": "lari", "₿": "bitcoin", "℠": "sm", "™": "tm", "∂": "d",
    "∆": "delta", "∑": "sum", "∞": "infinity", "♥": "love", "元": "yuan", "円": "yen",
    "﷼": "rial",
}

# JavaScript's \s
_JS_WS = " \f\n\r\t\v\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
_REMOVE = re.compile(f"[^A-Za-z0-9_{_JS_WS}$*_+~.()'\"!\\-:@]+")
_SPACES = re.compile(f"[{_JS_WS}]+")


class SlugifyError(Exception):
    pass


def _map(ch: str) -> str:
    if ch in CHAR_MAP:
        return CHAR_MAP[ch]
    if ord(ch) < 128:
        return ch
    if "\u00c0" <= ch <= "\u024f":
        base = "".join(c for c in unicodedata.normalize("NFKD", ch) if ord(c) < 128)
        if base:
            return base
    return ch


def slugify(value, replacement: str = "-") -> str:
    if not isinstance(value, str):
        raise SlugifyError("slugify: string argument expected")
    out = []
    for ch in unicodedata.normalize("NFC", value):
        mapped = _map(ch)
        out.append(" " if mapped == replacement else mapped)
    slug = _REMOVE.sub("", "".join(out))
    spaces = "".join(chr(c) for c in range(0x2000, 0x200b))
    slug = slug.strip(_JS_WS.replace("\u2000-\u200a", spaces))
    return _SPACES.sub(replacement, slug)
