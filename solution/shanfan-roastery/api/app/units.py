from decimal import Decimal, InvalidOperation


def _dec(kg: str) -> Decimal:
    try:
        value = Decimal(str(kg).strip())
    except (InvalidOperation, ValueError):
        raise ValueError("不是合法的千克数")
    if not value.is_finite() or value <= 0:
        raise ValueError("千克数必须为正数")
    grams = value * 1000
    if grams != grams.to_integral_value():
        raise ValueError("千克数最多三位小数")
    return value


def kg_to_grams(kg: str) -> int:
    return int(_dec(kg) * 1000)


def normalize_kg(kg: str) -> str:
    return format(_dec(kg).quantize(Decimal("0.001")), "f")


def grams_to_kg(grams: int) -> str:
    return format((Decimal(grams) / Decimal(1000)).quantize(Decimal("0.001")), "f")
