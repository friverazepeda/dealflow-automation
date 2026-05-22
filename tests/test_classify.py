from unittest.mock import patch, MagicMock
import pytest
from pipeline.classify import (
    gemini_classify,
    classify_vertical,
    classify_subsegment,
    classify_business_model,
    classify_ai_depth,
    generate_one_liner,
)

MOCK_RESPONSE = {
    "candidates": [{"content": {"parts": [{"text": "FinTech"}]}}]
}


def _mock_post(status=200, text="FinTech"):
    mock = MagicMock()
    mock.status_code = status
    mock.json.return_value = {"candidates": [{"content": {"parts": [{"text": text}]}}]}
    mock.text = text
    return mock


@patch("pipeline.classify.requests.post")
def test_gemini_classify_success(mock_post):
    mock_post.return_value = _mock_post(200, "FinTech")
    result = gemini_classify("sys", "prompt")
    assert result == "FinTech"


@patch("pipeline.classify.requests.post")
def test_gemini_classify_strips_punctuation(mock_post):
    mock_post.return_value = _mock_post(200, "FinTech.")
    result = gemini_classify("sys", "prompt")
    assert result == "FinTech"


@patch("pipeline.classify.requests.post")
def test_gemini_classify_non_200_returns_none(mock_post):
    mock_post.return_value = _mock_post(500, "error")
    result = gemini_classify("sys", "prompt", max_retries=1)
    assert result is None


@patch("pipeline.classify.requests.post")
def test_gemini_classify_429_retries(mock_post):
    ok = _mock_post(200, "B2B")
    rate_limited = _mock_post(429, "")
    mock_post.side_effect = [rate_limited, ok]
    with patch("pipeline.classify.time.sleep"):
        result = gemini_classify("sys", "prompt", max_retries=3)
    assert result == "B2B"


@patch("pipeline.classify.gemini_classify", return_value="FinTech")
def test_classify_vertical(mock_gc):
    result = classify_vertical("A payments startup", "https://example.com")
    assert result == "FinTech"
    mock_gc.assert_called_once()


@patch("pipeline.classify.gemini_classify", return_value="B2B Payments, Lending Infrastructure")
def test_classify_subsegment(mock_gc):
    result = classify_subsegment("A payments startup", "FinTech", "https://example.com")
    assert "B2B Payments" in result


@patch("pipeline.classify.gemini_classify", return_value="B2B SaaS")
def test_classify_business_model(mock_gc):
    result = classify_business_model("A B2B SaaS company", "https://example.com")
    assert result == "B2B SaaS"


@patch("pipeline.classify.gemini_classify", return_value="agent/app-layer")
def test_classify_ai_depth(mock_gc):
    result = classify_ai_depth("Uses GPT-4 for document review", "https://example.com")
    assert result == "agent/app-layer"


@patch("pipeline.classify.gemini_classify", return_value="A startup that automates payments for SMBs")
def test_generate_one_liner(mock_gc):
    result = generate_one_liner("https://example.com")
    assert "payments" in result.lower()


@patch("pipeline.classify.gemini_classify", return_value=None)
def test_classify_vertical_none_when_gemini_fails(mock_gc):
    result = classify_vertical(None, None)
    assert result is None
