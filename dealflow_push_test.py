import os
import requests
import json

# Try to load .env if available, otherwise assume vars are set in environment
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

def find_record(table, field, value):
    """Searches for a record matching a specific field value."""
    url = f"https://api.airtable.com/v0/{BASE_ID}/{table}"
    # Airtable formula to match the field
    params = {"filterByFormula": f"{{{field}}} = '{value}'"}
    
    response = requests.get(url, headers=HEADERS, params=params)
    response.raise_for_status()
    
    records = response.json().get("records", [])
    if records:
        return records[0]["id"] # Return the first matching record ID
    return None

def create_record(table, fields):
    """Creates a new record in the specified table."""
    url = f"https://api.airtable.com/v0/{BASE_ID}/{table}"
    data = {
        "records": [
            {"fields": fields}
        ]
    }
    response = requests.post(url, headers=HEADERS, json=data)
    if response.status_code != 200:
        print(f"Error creating {table}: {response.text}")
    response.raise_for_status()
    
    return response.json()["records"][0]["id"]

def process_startup_row(row):
    print(f"\n--- Processing: {row['Startup Name']} ---")

    # ---------------------------------------------------------
    # 1. COMPANY
    # ---------------------------------------------------------
    company_id = find_record("Company", "Name", row["Startup Name"])
    if company_id:
        print(f"[Company] Found existing: {company_id}")
    else:
        company_fields = {
            "Name": row["Startup Name"],
            "Legal Name": row["Startup Name"],
            "Website": row["Website"],
            "Is Startup": True,
            "From Scraper": True
        }
        company_id = create_record("Company", company_fields)
        print(f"[Company] Created new: {company_id}")

    # ---------------------------------------------------------
    # 2. STARTUP
    # ---------------------------------------------------------
    startup_id = find_record("Startup", "Name", row["Startup Name"])
    if startup_id:
        print(f"[Startup] Found existing: {startup_id}")
    else:
        startup_fields = {
            "Name": row["Startup Name"],
            "Legal Name": row["Startup Name"],
            "Company": [company_id], # Link to Company table
            "Website": row["Website"],
            "From Scraper": True
            # Airtable dropdowns/multiple selects need exact string matches
            # "Sectors/Vertical": row.get("Sector"), 
            # "Business Model": [row.get("Business Model")] if row.get("Business Model") else []
        }
        # Safely add optional fields if they exist in the row
        if row.get("Description"):
            startup_fields["One Liner"] = row["Description"]
            
        startup_id = create_record("Startup", startup_fields)
        print(f"[Startup] Created new: {startup_id}")

    # ---------------------------------------------------------
    # 3. CONTACT (Founder)
    # ---------------------------------------------------------
    if row.get("Email"):
        contact_id = find_record("Contact", "Email", row["Email"])
        if contact_id:
            print(f"[Contact] Found existing: {contact_id}")
            # Note: We might want to update the link to Company if it's missing, 
            # but skipping update logic for this MVP test.
        else:
            contact_fields = {
                "Email": row["Email"],
                "First Name": row["First Name"],
                "Last Name": row["Last Name"],
                "Company": [company_id], # Link directly to Company table (Airtable lookups handle the rest)
                "From Scraper": True
            }
            if row.get("LinkedIn"):
                contact_fields["LinkedIn"] = row["LinkedIn"]
                
            contact_id = create_record("Contact", contact_fields)
            print(f"[Contact] Created new: {contact_id}")

    # ---------------------------------------------------------
    # 4. DEAL FLOW (Opportunity)
    # ---------------------------------------------------------
    # Create an opportunity name, e.g. "TestStartup - Seed Round"
    opp_name = f"{row['Startup Name']} - Prospect"
    
    deal_id = find_record("Deal Flow", "Opportunity Name", opp_name)
    if deal_id:
        print(f"[Deal Flow] Found existing: {deal_id}")
    else:
        deal_fields = {
            "Opportunity Name": opp_name,
            "Startup": [startup_id], # Link to Startup table
            "Source": "Outbound",
        }
        deal_id = create_record("Deal Flow", deal_fields)
        print(f"[Deal Flow] Created new: {deal_id}")

    print("--- Done! ---")

if __name__ == "__main__":
    # Dummy data simulating a row from "Startups - Clean"
    sample_row = {
        "Email": "founder@testopenclaw.com",
        "First Name": "Jane",
        "Last Name": "Doe",
        "LinkedIn": "https://linkedin.com/in/janedoe123",
        "Startup Name": "OpenClaw Test Systems",
        "Website": "https://openclaw.ai",
        "Description": "Testing the Airtable Pipeline automation.",
        "Sector": "SaaS",
        "Business Model": "B2B"
    }
    
    process_startup_row(sample_row)
