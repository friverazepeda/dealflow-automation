import gspread
from google.oauth2.service_account import Credentials
import json

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/drive.readonly"
]

def test_sheet_connection():
    try:
        # Authenticate
        creds = Credentials.from_service_account_file(
            "google-credentials.json",
            scopes=SCOPES
        )
        client = gspread.authorize(creds)
        
        # Open the specific sheet by ID
        sheet_id = "1f_oY1q84eMCoWFNS2kqNAnGEehZfjVFA4_V1Advfx4Y"
        workbook = client.open_by_key(sheet_id)
        
        # Open the "Startups - Clean " worksheet (note the space at the end if it exists in your tab name)
        # Let's try to find it by name or just list all worksheets to be safe
        worksheets = workbook.worksheets()
        print("Successfully connected! Found the following tabs:")
        for ws in worksheets:
            print(f"- {ws.title}")
            
        # Try to grab the "Startups - Clean " tab
        # Based on the earlier extraction, there might be a trailing space
        clean_sheet = next((ws for ws in worksheets if "Startups - Clean" in ws.title), None)
        
        if clean_sheet:
            print(f"\nPulling sample records from: '{clean_sheet.title}'")
            records = clean_sheet.get_all_records()
            print(f"Total rows found: {len(records)}")
            
            # Print the first row with 'Send to Zapier' = TRUE to verify parsing
            for record in records:
                if str(record.get("Send to Zapier", "")).upper() == "TRUE":
                    print("\nSample Target Row found:")
                    print(json.dumps(record, indent=2))
                    break
        else:
            print("\nCould not find 'Startups - Clean' tab.")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_sheet_connection()
