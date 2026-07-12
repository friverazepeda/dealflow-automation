"""
Dry-run integration tests. These run against the live Google Sheet but make no writes.
Set SHEET_ID, GOOGLE_CREDENTIALS_PATH, GEMINI_API_KEY, AIRTABLE_PAT, AIRTABLE_BASE_ID in env.
"""
import os
import pytest
from unittest.mock import patch, MagicMock


@pytest.fixture
def mock_sheet_rows():
    return [
        (
            2,
            {
                "Email": "founder@acme.com",
                "First Name": "Jane",
                "Last Name": "Doe",
                "Gender": "Female",
                "LinkedIn": "https://linkedin.com/in/janedoe",
                "Country": "Mexico",
                "Startup Name": "AcmePay",
                "Stage": "Seed",
                "HQ Location": "Mexico City, Mexico",
                "Sectors/Vertical": "",
                "Sug-segment/Niche": "",
                "Business Model": "",
                "Website": "https://acmepay.com",
                "One Liner": "",
                "Round Type": "Pre-Seed",
                "Last Round (Date)": "2024-01-15",
                "Round Size": "500000",
                "Named Investors": "Angel Fund",
                "Fundraising Signal Eval": "Strong",
                "Send to Airtable": "1",
                "In Airtable": "",
            },
        )
    ]


@patch("pipeline.pipeline.connect_sheet")
@patch("pipeline.pipeline.get_pending_rows")
@patch("pipeline.pipeline.classify_vertical", return_value="FinTech")
@patch("pipeline.pipeline.classify_subsegment", return_value="B2B Payments")
@patch("pipeline.pipeline.classify_business_model", return_value="B2B")
@patch("pipeline.pipeline.classify_ai_depth", return_value="not-material")
@patch("pipeline.pipeline.generate_one_liner", return_value="AcmePay enables payments for SMBs")
@patch("pipeline.pipeline.batch_write_classification")
def test_run_classify_dry_run(
    mock_batch_write,
    mock_one_liner,
    mock_ai_depth,
    mock_biz,
    mock_subseg,
    mock_vertical,
    mock_pending,
    mock_connect,
    mock_sheet_rows,
):
    mock_pending.return_value = mock_sheet_rows
    from pipeline.pipeline import run_classify

    result = run_classify(dry_run=True)

    assert result["classified"] == 1
    assert result["one_liners_generated"] == 1
    assert len(result["errors"]) == 0
    assert result["ai_depth_map"][2] == "not-material"
    mock_batch_write.assert_not_called()


@patch("pipeline.pipeline.connect_sheet")
@patch("pipeline.pipeline.get_pending_rows")
@patch("pipeline.pipeline.classify_ai_depth", return_value="not-material")
@patch("pipeline.pipeline.find_or_create_or_enrich", return_value="recXXXXXXXXXXXXXX")
@patch("pipeline.pipeline.write_back_success")
def test_run_import_dry_run(
    mock_write_back,
    mock_enrich,
    mock_ai_depth,
    mock_pending,
    mock_connect,
    mock_sheet_rows,
):
    mock_pending.return_value = mock_sheet_rows
    from pipeline.pipeline import run_import

    result = run_import(dry_run=True)

    assert len(result["errors"]) == 0
    mock_write_back.assert_not_called()
    assert mock_enrich.call_count == 3  # Contact + Startup + Deal Flow


@patch("pipeline.pipeline.connect_sheet")
@patch("pipeline.pipeline.get_pending_rows")
@patch("pipeline.pipeline.classify_ai_depth", return_value="not-material")
@patch("pipeline.pipeline.find_or_create_or_enrich", return_value="recXXXXXXXXXXXXXX")
@patch("pipeline.pipeline.write_back_success")
def test_run_import_skips_no_email(
    mock_write_back,
    mock_enrich,
    mock_ai_depth,
    mock_pending,
    mock_connect,
):
    row_no_email = (
        3,
        {
            "Email": "Not Found",
            "First Name": "",
            "Last Name": "",
            "Gender": "",
            "LinkedIn": "",
            "Country": "",
            "Startup Name": "NoEmailCo",
            "Stage": "Pre-Seed",
            "HQ Location": "Bogota",
            "Sectors/Vertical": "FinTech",
            "Sug-segment/Niche": "B2B Payments",
            "Business Model": "B2B",
            "Website": "https://noemail.co",
            "One Liner": "A company with no email",
            "Round Type": "Pre-Seed",
            "Last Round (Date)": "",
            "Round Size": "",
            "Named Investors": "",
            "Fundraising Signal Eval": "",
            "Send to Airtable": "1",
            "In Airtable": "",
        },
    )
    mock_pending.return_value = [row_no_email]
    from pipeline.pipeline import run_import

    result = run_import(dry_run=True)

    assert len(result["errors"]) == 0
    assert mock_enrich.call_count == 2  # Startup + Deal Flow only (no Contact)


@patch("pipeline.pipeline.connect_sheet")
@patch("pipeline.pipeline.get_pending_rows")
def test_run_import_skips_missing_startup_name(mock_pending, mock_connect):
    bad_row = (4, {"Startup Name": "", "Email": "x@x.com", "Send to Airtable": "1", "In Airtable": ""})
    mock_pending.return_value = [bad_row]
    from pipeline.pipeline import run_import

    result = run_import(dry_run=True)

    assert len(result["errors"]) == 1
    assert result["errors"][0]["error"] == "missing Startup Name"
