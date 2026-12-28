from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from services.errors import AppError


def rupees_to_paise(value, label="Amount"):
    if isinstance(value, bool) or value is None or (isinstance(value, str) and not value.strip()):
        raise AppError(f"Enter a valid {label.lower()}")
    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise AppError(f"Enter a valid {label.lower()}")
    if amount < 0:
        raise AppError(f"{label} cannot be negative")
    if amount > Decimal("100000"):
        raise AppError(f"{label} is too large")
    quantized = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(quantized * 100)


def parse_whole_number(value, label, minimum, maximum):
    if isinstance(value, bool) or value is None:
        raise AppError(f"{label} must be a whole number")
    if isinstance(value, str):
        text = value.strip()
        if not text.isdigit():
            raise AppError(f"{label} must be a whole number")
        value = int(text)
    elif isinstance(value, float):
        if not value.is_integer():
            raise AppError(f"{label} must be a whole number")
        value = int(value)
    if not isinstance(value, int) or value < minimum or value > maximum:
        raise AppError(f"{label} must be between {minimum} and {maximum}")
    return value


def parse_bool(value, label="Value"):
    if isinstance(value, bool):
        return value
    if value in (1, "1", "true", "True", "on", "yes"):
        return True
    if value in (0, "0", "false", "False", "off", "no", "", None):
        return False
    raise AppError(f"Invalid {label.lower()}")
