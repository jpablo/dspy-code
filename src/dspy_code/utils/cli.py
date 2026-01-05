from typing import Optional


def parse_ssl_verify(value: Optional[str]) -> Optional[bool | str]:
    if value is None:
        return None

    normalized = value.strip().lower()
    if normalized in {"true", "1", "yes", "y"}:
        return True
    if normalized in {"false", "0", "no", "n"}:
        return False

    return value
