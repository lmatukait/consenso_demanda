import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from unicodedata import normalize

from app.importers.bases.mapping import COLUMN_ALIASES

MONTHS = {
    "jan": 1,
    "fev": 2,
    "mar": 3,
    "abr": 4,
    "mai": 5,
    "jun": 6,
    "jul": 7,
    "ago": 8,
    "set": 9,
    "out": 10,
    "nov": 11,
    "dez": 12,
}


def normalize_text(value: object) -> str:
    text = str(value or "").strip().casefold()
    decomposed = normalize("NFKD", text)
    return "".join(char for char in decomposed if not char.encode("ascii", "ignore") == b"")


def normalize_header(value: object) -> str:
    return re.sub(r"[^a-z0-9$]+", " ", normalize_text(value)).strip()


ALIAS_LOOKUP = {
    normalize_header(alias): canonical
    for canonical, aliases in COLUMN_ALIASES.items()
    for alias in aliases
}


def canonical_header(value: object) -> str | None:
    return ALIAS_LOOKUP.get(normalize_header(value))


def parse_month(value: object) -> int | None:
    if isinstance(value, (date, datetime)):
        return value.month
    if isinstance(value, int) and 1 <= value <= 12:
        return value
    text = normalize_header(value)
    if not text:
        return None
    token = text.split()[0][:3]
    if token in MONTHS:
        return MONTHS[token]
    try:
        number = int(float(text.replace(",", ".")))
    except ValueError:
        return None
    return number if 1 <= number <= 12 else None


def parse_month_year(value: object, default_year: int | None = None) -> tuple[int, int] | None:
    if isinstance(value, (date, datetime)):
        return value.year, value.month
    text = normalize_header(value).replace(" ", "/")
    match = re.fullmatch(r"([a-z]{3,9}|\d{1,2})/(\d{2,4})", text)
    if match:
        month = parse_month(match.group(1))
        year = int(match.group(2))
        if year < 100:
            year += 2000
        return (year, month) if month else None
    month = parse_month(value)
    return (default_year, month) if default_year and month else None


def parse_decimal(value: object, precision: int = 4) -> Decimal | None:
    quantizer = Decimal("1").scaleb(-precision)
    if value is None or value == "":
        return None
    if isinstance(value, Decimal):
        return value.quantize(quantizer)
    if isinstance(value, (int, float)):
        return Decimal(str(value)).quantize(quantizer)
    text = str(value).strip().replace("\u00a0", "").replace(" ", "")
    if not text:
        return None
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    else:
        text = text.replace(",", "")
    try:
        return Decimal(text).quantize(quantizer)
    except InvalidOperation:
        return None


def parse_int(value: object) -> int | None:
    decimal = parse_decimal(value)
    return int(decimal) if decimal is not None else None


def clean_string(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.casefold() in {"none", "nan"}:
        return None
    if re.fullmatch(r"-?\d+\.0", text):
        return text[:-2]
    return text


def normalize_business_value(field: str, value: object):
    if field == "ano":
        return parse_int(value)
    if field == "mes":
        return parse_month(value)
    if field in {"valor_rs", "quantidade", "estoque", "positivacao"}:
        return parse_decimal(value)
    text = clean_string(value)
    if field == "uf" and text:
        return text.upper()[:2]
    if field == "canal" and text:
        normalized = normalize_header(text)
        if normalized in {"rede", "redes"}:
            return "Redes"
        if normalized in {"ed", "independente ed"}:
            return "ED"
        if normalized in {"opl", "independente ol", "independente opl"}:
            return "OPL"
    return text


def should_mirror_sellin_to_sellout(canal: object, divisional: object = None) -> bool:
    """Return whether a normalized Sell-In row also feeds Sell-Out."""
    normalized_channel = clean_string(canal)
    normalized_division = clean_string(divisional)
    if normalized_channel is None:
        return False
    if normalized_channel.casefold() in {"opl", "redes"}:
        return False
    return normalized_division is None or normalized_division.casefold() != "redes"
