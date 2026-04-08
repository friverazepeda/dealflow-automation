import os
import gspread
import requests
from google.oauth2.service_account import Credentials
import json

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

AIRTABLE_PAT = os.environ.get("AIRTABLE_PAT")
BASE_ID = os.environ.get("AIRTABLE_BASE_ID")

HEADERS = {
    "Authorization": f"Bearer {AIRTABLE_PAT}",
    "Content-Type": "application/json"
}

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

def find_record(table, field, value):
    url = f"https://api.airtable.com/v0/{BASE_ID}/{table}"
    params = {"filterByFormula": f"{{{field}}} = '{value}'"}
    response = requests.get(url, headers=HEADERS, params=params)
    response.raise_for_status()
    records = response.json().get("records", [])
    if records:
        return records[0]["id"]
    return None

def create_record(table, fields):
    url = f"https://api.airtable.com/v0/{BASE_ID}/{table}"
    data = {"records": [{"fields": fields}]}
    response = requests.post(url, headers=HEADERS, json=data)
    if response.status_code != 200:
        print(f"Error creating {table}: {response.text}")
    response.raise_for_status()
    return response.json()["records"][0]["id"]

def process_startup_row(row):
    print(f"\n--- Processing: {row['Startup Name']} ---")
    
    # Skip if missing essential data
    if not row.get("Startup Name"):
        print("Skipping: No Startup Name")
        return False

    try:
        # 1. COMPANY
        company_id = find_record("Company", "Name", row["Startup Name"])
        if company_id:
            print(f"[Company] Found existing: {company_id}")
        else:
            company_fields = {
                "Name": row["Startup Name"],
                "Legal Name": row["Startup Name"],
                "Is Startup": True,
                "From Scraper": True
            }
            if row.get("Website"): company_fields["Website"] = row["Website"]
            company_id = create_record("Company", company_fields)
            print(f"[Company] Created new: {company_id}")

        # 2. STARTUP
        startup_id = find_record("Startup", "Name", row["Startup Name"])
        if startup_id:
            print(f"[Startup] Found existing: {startup_id}")
        else:
            startup_fields = {
                "Name": row["Startup Name"],
                "Legal Name": row["Startup Name"],
                "Company": [company_id],
                "From Scraper": True
            }
            if row.get("Website"): startup_fields["Website"] = row["Website"]
            if row.get("Description"): startup_fields["One Liner"] = row["Description"]
            
            # Note: Airtable multiple selects/dropdowns need exact string matches or they fail
            # Safest to omit Sector/Business Model for this MVP unless we guarantee exact matches
            
            startup_id = create_record("Startup", startup_fields)
            print(f"[Startup] Created new: {startup_id}")

        # 3. CONTACT
        email_val = str(row.get("Email", "")).strip()
        if email_val and email_val.lower() != "not found":
            contact_id = find_record("Contact", "Email", email_val)
            if contact_id:
                print(f"[Contact] Found existing: {contact_id}")
            else:
                contact_fields = {
                    "Email": email_val,
                    "Company": [company_id],
                    "From Scraper": True
                }
                if row.get("First Name") and str(row.get("First Name")).strip().lower() != "not found": 
                    contact_fields["First Name"] = row["First Name"]
                if row.get("Last Name") and str(row.get("Last Name")).strip().lower() != "not found": 
                    contact_fields["Last Name"] = row["Last Name"]
                if row.get("LinkedIn") and str(row.get("LinkedIn")).strip().lower() != "not found": 
                    contact_fields["LinkedIn"] = row["LinkedIn"]
                
                contact_id = create_record("Contact", contact_fields)
                print(f"[Contact] Created new: {contact_id}")

        # 4. DEAL FLOW
        opp_name = f"{row['Startup Name']} - Prospect"
        deal_id = find_record("Deal Flow", "Opportunity Name", opp_name)
        if deal_id:
            print(f"[Deal Flow] Found existing: {deal_id}")
        else:
            deal_fields = {
                "Opportunity Name": opp_name,
                "Startup": [startup_id],
                "Source": "Outbound",
            }
            deal_id = create_record("Deal Flow", deal_fields)
            print(f"[Deal Flow] Created new: {deal_id}")

        return True

    except Exception as e:
        print(f"Error processing row {row['Startup Name']}: {e}")
        return False

def run_pipeline():
    print("Connecting to Google Sheets...")
    creds = Credentials.from_service_account_file("google-credentials.json", scopes=SCOPES)
    client = gspread.authorize(creds)
    
    sheet_id = "1f_oY1q84eMCoWFNS2kqNAnGEehZfjVFA4_V1Advfx4Y"
    workbook = client.open_by_key(sheet_id)
    
    # Get the correct worksheet
    worksheets = workbook.worksheets()
    clean_sheet = next((ws for ws in worksheets if "Startups - Clean" in ws.title), None)
    
    if not clean_sheet:
        print("Could not find 'Startups - Clean' tab.")
        return

    # Fetch all records
    records = clean_sheet.get_all_records()
    headers = clean_sheet.row_values(1)
    
    # Find column indices for updates (1-indexed for gspread)
    send_to_airtable_col = headers.index("Send to Airtable") + 1 if "Send to Airtable" in headers else None
    in_airtable_col = headers.index("In Airtable") + 1 if "In Airtable" in headers else None
    
    if not send_to_airtable_col or not in_airtable_col:
        print("Error: Missing 'Send to Airtable' or 'In Airtable' columns.")
        return

    updates = []
    
    # Process rows
    # gspread get_all_records() returns a list of dicts. 
    # Row indices in gspread are 1-indexed, and row 1 is headers.
    # So record at index 0 is row 2 in the sheet.
    for i, row in enumerate(records):
        sheet_row_index = i + 2 
        
        # Check if it needs processing
        # You mentioned 1 for True, 0/Null for False
        send_val = str(row.get("Send to Airtable", "")).strip()
        in_airtable_val = str(row.get("In Airtable", "")).strip()
        
        if send_val == "1" and in_airtable_val != "1":
            success = process_startup_row(row)
            
            if success:
                # Mark as In Airtable = 1, Send to Airtable = 0
                # Using batch update for efficiency
                updates.append({'range': f'{gspread.utils.rowcol_to_a1(sheet_row_index, send_to_airtable_col)}', 'values': [[0]]})
                updates.append({'range': f'{gspread.utils.rowcol_to_a1(sheet_row_index, in_airtable_col)}', 'values': [[1]]})

    # Apply batch updates back to Google Sheet
    if updates:
        print(f"\nApplying {len(updates)//2} success updates back to Google Sheets...")
        clean_sheet.batch_update(updates)
        print("Done!")
    else:
        print("\nNo rows to update or process.")

if __name__ == "__main__":
    run_pipeline()
