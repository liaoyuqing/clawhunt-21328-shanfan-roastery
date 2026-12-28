def kg_to_grams(kg: str) -> int:
    return int(float(kg) * 1000)


def normalize_kg(kg: str) -> str:
    return kg


def grams_to_kg(grams: int) -> str:
    return "%.3f" % (grams / 1000.0)
