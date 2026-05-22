import datetime


def clean_val(v):
    """Return None for empty/Not Found/artifacts. Return clean string otherwise."""
    if v is None:
        return None
    if isinstance(v, (datetime.datetime, datetime.date)):
        return v.strftime("%Y-%m-%d")
    s = str(v).strip()
    if not s or s.lower() in ("not found", "n/a", "not public", "missing data"):
        return None
    if s.endswith(".0") and s[:-2].isdigit():
        s = s[:-2]
    return s
