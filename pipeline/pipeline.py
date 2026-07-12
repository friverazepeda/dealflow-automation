from pipeline.transform import clean_val
from pipeline.classify import (
    classify_vertical,
    classify_subsegment,
    classify_business_model,
    classify_ai_depth,
    generate_one_liner,
)
from pipeline.gsheets import connect_sheet, get_pending_rows, write_back_success, batch_write_classification
from pipeline.airtable import find_or_create_or_enrich


_VALID_BUSINESS_MODELS = frozenset(["B2B", "B2C", "B2B2C"])
_VALID_ROUND_TYPES = frozenset(["Pre-Seed", "Seed", "Pre-Series A", "Series A"])

_VALID_VERTICALS = frozenset([
    "Logistics and Supply Chain", "EdTech", "FinTech", "Enterprise SaaS",
    "RetailTech", "InsurTech", "LegalTech", "PropTech", "AgTech", "HealthTech",
    "HRTech", "ClimateTech", "TravelTech", "MarTech", "Cybersecurity",
    "Gaming/eSports", "DevTools", "eCommerce", "IoT", "Consumer Tech", "NA",
])


def _as_list(val):
    """Wrap a non-None string in a list (for Airtable multi-select fields)."""
    return [val] if val else None


def _safe_business_model(val):
    """Return val as a single-item list only if it's a recognized Airtable option."""
    if val and val in _VALID_BUSINESS_MODELS:
        return [val]
    return None


def _safe_vertical(val):
    """Return val only if it's a recognized Airtable vertical option."""
    if val and val in _VALID_VERTICALS:
        return val
    return None


def _as_number(val):
    """Convert a string like '500000' or '$1,900,000' to a float, or return None."""
    if val is None:
        return None
    try:
        return float(val.replace("$", "").replace(",", "").replace(" ", ""))
    except (ValueError, AttributeError):
        return None


def run_classify(dry_run=False):
    tab = connect_sheet()
    rows = get_pending_rows(tab)
    result = {
        "total": len(rows),
        "classified": 0,
        "one_liners_generated": 0,
        "skipped_no_data": 0,
        "ai_depth_map": {},
        "errors": [],
    }
    updates = []

    for row_idx, row in rows:
        startup = clean_val(row.get("Startup Name")) or f"Row {row_idx}"
        if not clean_val(row.get("Startup Name")):
            result["skipped_no_data"] += 1
            continue
        try:
            url = clean_val(row.get("Website"))
            one_liner = clean_val(row.get("One Liner"))

            update = {"row": row_idx}

            if not one_liner and url:
                one_liner = generate_one_liner(url)
                if one_liner:
                    update["N"] = one_liner
                    result["one_liners_generated"] += 1

            vertical = classify_vertical(one_liner, url)
            update["J"] = vertical

            subseg = classify_subsegment(one_liner, vertical, url)
            update["K"] = subseg

            biz_model = classify_business_model(one_liner, url)
            update["L"] = biz_model

            ai_depth = classify_ai_depth(one_liner, url)
            result["ai_depth_map"][row_idx] = ai_depth

            updates.append(update)
            result["classified"] += 1

        except Exception as e:
            result["errors"].append({"row": row_idx, "startup": startup, "error": str(e)})

    if not dry_run:
        batch_write_classification(tab, updates)

    return result


def run_import(classify_result=None, dry_run=False):
    tab = connect_sheet()
    rows = get_pending_rows(tab)
    ai_depth_map = (classify_result or {}).get("ai_depth_map", {})

    result = {
        "total": len(rows),
        "contacts": {"created": 0, "enriched": 0, "skipped": 0},
        "startups": {"created": 0, "enriched": 0},
        "deals": {"created": 0, "enriched": 0},
        "errors": [],
    }

    for row_idx, row in rows:
        startup_name = clean_val(row.get("Startup Name"))
        if not startup_name:
            result["errors"].append({"row": row_idx, "error": "missing Startup Name"})
            continue
        try:
            ai_depth = ai_depth_map.get(row_idx) or classify_ai_depth(
                clean_val(row.get("One Liner")), clean_val(row.get("Website"))
            )

            # Company (parent of both Startup and Contact)
            company_id, _ = find_or_create_or_enrich(
                "Company",
                "Legal Name",
                startup_name,
                {
                    "Legal Name": startup_name,
                    "Name": startup_name,
                    "Website": clean_val(row.get("Website")),
                    "Is Startup": True,
                    "From Scraper": True,
                },
            )

            # Contact
            contact_id = None
            email = clean_val(row.get("Email"))
            if email:
                contact_id, contact_created = find_or_create_or_enrich(
                    "Contact",
                    "Email",
                    email,
                    {
                        "Email": email,
                        "First Name": clean_val(row.get("First Name")),
                        "Last Name": clean_val(row.get("Last Name")),
                        "Gender": clean_val(row.get("Gender")),
                        "LinkedIn": clean_val(row.get("LinkedIn")),
                        "Company": [company_id],
                        "Roles": ["FOUNDER"],
                        "From Scraper": True,
                    },
                )
                if contact_created:
                    result["contacts"]["created"] += 1
                else:
                    result["contacts"]["enriched"] += 1
            else:
                result["contacts"]["skipped"] += 1

            # Startup
            startup_id, startup_created = find_or_create_or_enrich(
                "Startup",
                "Legal Name",
                startup_name,
                {
                    "Legal Name": startup_name,
                    "Name": startup_name,
                    "Company": [company_id],
                    "Sectors/Vertical": _safe_vertical(clean_val(row.get("Sectors/Vertical"))),
                    "Business Model": _safe_business_model(clean_val(row.get("Business Model"))),
                    "Website": clean_val(row.get("Website")),
                    "One Liner": clean_val(row.get("One Liner")),
                    "AI Depth": ai_depth,
                    "From Scraper": True,
                },
            )
            if startup_created:
                result["startups"]["created"] += 1
            else:
                result["startups"]["enriched"] += 1

            # Deal Flow
            opp_name = f"{startup_name} - Prospect"
            deal_fields = {
                "Opportunity Name": opp_name,
                "Startup": [startup_id],
                "Round Type": clean_val(row.get("Round Type")) if clean_val(row.get("Round Type")) in _VALID_ROUND_TYPES else None,
                "Round Size": _as_number(clean_val(row.get("Round Size"))),
                "Source": "Outbound",
                "Stage": "Incoming",
                "Status": "Evaluate",
            }
            _, deal_created = find_or_create_or_enrich("Deal Flow", "Opportunity Name", opp_name, deal_fields)
            if deal_created:
                result["deals"]["created"] += 1
            else:
                result["deals"]["enriched"] += 1

            if not dry_run:
                write_back_success(tab, row_idx)

        except Exception as e:
            result["errors"].append({"row": row_idx, "startup": startup_name, "error": str(e)})

    return result


def run_full(dry_run=False):
    classify_result = run_classify(dry_run=dry_run)
    import_result = run_import(classify_result=classify_result, dry_run=dry_run)
    return {"classify": classify_result, "import": import_result}


def get_status():
    tab = connect_sheet()
    rows = tab.get_all_records()
    total = classified = imported = pending = 0
    for row in rows:
        if not row.get("Startup Name"):
            continue
        total += 1
        if row.get("Sectors/Vertical"):
            classified += 1
        w = str(row.get("In Airtable") or "").strip()
        if w in ("1", "1.0"):
            imported += 1
        else:
            v = str(row.get("Send to Airtable") or "").strip()
            if v in ("1", "1.0"):
                pending += 1
    return {"total": total, "classified": classified, "imported": imported, "pending": pending}
