import os
import requests
from pipeline.transform import clean_val

BASE_ID = os.environ.get("AIRTABLE_BASE_ID", "")
HEADERS = {
    "Authorization": f"Bearer {os.environ.get('AIRTABLE_PAT', '')}",
    "Content-Type": "application/json",
}


def _get_headers():
    """Build headers fresh from env (supports late binding after load_dotenv)."""
    return {
        "Authorization": f"Bearer {os.environ.get('AIRTABLE_PAT', '')}",
        "Content-Type": "application/json",
    }


def _base_id():
    return os.environ.get("AIRTABLE_BASE_ID", BASE_ID)


def find_record(table, field, value):
    """Return (record_id, existing_fields) or (None, {})."""
    url = f"https://api.airtable.com/v0/{_base_id()}/{table}"
    formula = f"{{{field}}} = '{str(value).replace(chr(39), chr(39)*2)}'"
    r = requests.get(url, headers=_get_headers(), params={"filterByFormula": formula})
    r.raise_for_status()
    records = r.json().get("records", [])
    if records:
        return records[0]["id"], records[0].get("fields", {})
    return None, {}


def _raise_with_body(r):
    if not r.ok:
        try:
            detail = r.json()
        except Exception:
            detail = r.text[:200]
        raise Exception(f"{r.status_code} {r.url} — {detail}")


def create_record(table, fields):
    """Create record, return new record ID."""
    clean = {k: v for k, v in fields.items() if v is not None and v != "" and v != []}
    url = f"https://api.airtable.com/v0/{_base_id()}/{table}"
    r = requests.post(url, headers=_get_headers(), json={"records": [{"fields": clean}]})
    _raise_with_body(r)
    return r.json()["records"][0]["id"]


def patch_record(table, record_id, fields):
    """PATCH (partial update) — only touches supplied fields."""
    clean = {k: v for k, v in fields.items() if v is not None and v != "" and v != []}
    if not clean:
        return
    url = f"https://api.airtable.com/v0/{_base_id()}/{table}/{record_id}"
    r = requests.patch(url, headers=_get_headers(), json={"fields": clean})
    _raise_with_body(r)


def find_or_create_or_enrich(table, key_field, key_value, new_fields):
    """
    Find record by key field. If missing → create. If found → enrich empty fields only.
    Returns (record_id, was_created). Never overwrites existing Airtable data.
    """
    record_id, existing = find_record(table, key_field, key_value)
    if not record_id:
        return create_record(table, new_fields), True
    patch = {
        k: v for k, v in new_fields.items()
        if v is not None and v != "" and v != []
        and not existing.get(k)
    }
    patch_record(table, record_id, patch)
    return record_id, False
