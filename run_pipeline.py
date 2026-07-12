#!/usr/bin/env python3
import argparse
import json

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from pipeline.pipeline import run_classify, run_import, run_full, get_status


def main():
    parser = argparse.ArgumentParser(description="Dealflow Automation Pipeline")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--sync", action="store_true", help="Classify then import")
    group.add_argument("--classify", action="store_true", help="Classification only")
    group.add_argument("--import", dest="do_import", action="store_true", help="Import only")
    group.add_argument("--status", action="store_true", help="Show row counts")
    parser.add_argument("--dry-run", action="store_true", help="Simulate — no writes")
    args = parser.parse_args()

    if args.status:
        result = get_status()
        print(
            f"📋 Status\n"
            f"• Total rows: {result['total']}\n"
            f"• Classified: {result['classified']} | "
            f"Imported: {result['imported']} | "
            f"Pending: {result['pending']}"
        )
        return

    dry = args.dry_run

    if args.sync:
        result = run_full(dry_run=dry)
        c = result["classify"]
        i = result["import"]
        print(
            f"🤖 Classification complete\n"
            f"• Rows processed: {c['classified']} | "
            f"one-liners generated: {c['one_liners_generated']} | "
            f"errors: {len(c['errors'])}\n\n"
            f"📥 Import complete\n"
            f"• Contacts: {i['contacts']['created']} created | "
            f"{i['contacts']['enriched']} enriched | "
            f"{i['contacts']['skipped']} skipped (no email)\n"
            f"• Startups: {i['startups']['created']} created | "
            f"{i['startups']['enriched']} enriched\n"
            f"• Deal Flows: {i['deals']['created']} created | "
            f"{i['deals']['enriched']} enriched\n"
            f"• Errors: {len(i['errors'])}"
        )
        if c["errors"] or i["errors"]:
            print("\nErrors:")
            for e in c["errors"] + i["errors"]:
                print(f"  Row {e.get('row')}: {e.get('startup', '?')} — {e.get('error', e)}")

    elif args.classify:
        result = run_classify(dry_run=dry)
        print(
            f"🤖 Classification complete\n"
            f"• Rows processed: {result['classified']} | "
            f"one-liners generated: {result['one_liners_generated']} | "
            f"errors: {len(result['errors'])}"
        )
        if result["errors"]:
            for e in result["errors"]:
                print(f"  Row {e['row']}: {e.get('startup', '?')} — {e['error']}")

    elif args.do_import:
        result = run_import(dry_run=dry)
        i = result
        print(
            f"📥 Import complete\n"
            f"• Contacts: {i['contacts']['created']} created | "
            f"{i['contacts']['enriched']} enriched | "
            f"{i['contacts']['skipped']} skipped (no email)\n"
            f"• Startups: {i['startups']['created']} created | "
            f"{i['startups']['enriched']} enriched\n"
            f"• Deal Flows: {i['deals']['created']} created | "
            f"{i['deals']['enriched']} enriched\n"
            f"• Errors: {len(i['errors'])}"
        )
        if i["errors"]:
            for e in i["errors"]:
                print(f"  Row {e['row']}: {e.get('startup', '?')} — {e['error']}")


if __name__ == "__main__":
    main()
