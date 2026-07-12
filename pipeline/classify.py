import os
import time
import random
import requests

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
)

_VERTICALS = (
    "Logistics and Supply Chain, EdTech, FinTech, Enterprise SaaS, "
    "RetailTech, InsurTech, LegalTech, PropTech, AgTech, HealthTech, "
    "HRTech, ClimateTech, TravelTech, MarTech, Cybersecurity, "
    "Gaming/eSports, DevTools, eCommerce, IoT, Consumer Tech"
)

_SYS_VERTICAL = (
    "You are a Venture Capital analyst. Classify the startup into exactly ONE Vertical "
    f"from the following list: {_VERTICALS}. Rules: (1) Choose the most relevant Vertical. "
    "Only use \"Artificial Intelligence\" for companies focused exclusively on developing "
    "proprietary foundational models and core ML architectures. Use \"Enterprise SaaS\" for "
    "industry-agnostic horizontal software providing functional business tools like CRM, ERP, "
    "and collaboration suites. (2) If none fit, return \"NA\". "
    "(3) Return ONLY the Vertical name. No extra text, explanations, or punctuation."
)

_SYS_SUBSEGMENT = (
    "You are a Venture Capital analyst specializing in market taxonomy and startup classification. "
    "Your goal is to identify precise 2-5 word subsegments/niches for a startup. Focus on "
    "industry-standard terms (e.g., \"B2B Payments\", \"Lending Infrastructure\", "
    "\"Generative AI for Legal\"). Always return ONLY the niche names separated by commas."
)

_SYS_BUSINESS_MODEL = (
    "You are a Venture Capital analyst. Classify the startup's primary business model into one "
    "of these standard labels: B2B, B2C, B2B2C, Marketplace, SaaS, B2B SaaS, Consumer, or Hybrid. "
    "Return ONLY the label. No extra text."
)

_SYS_AI_DEPTH = (
    "You are a Venture Capital analyst. Classify this startup into exactly ONE AI Depth label "
    "from: foundation/model-builder, agent/app-layer, not-material. "
    "Use these definitions: "
    "foundation/model-builder: trains/hosts proprietary models; publishes benchmarks; sells model "
    "access; runs training/fine-tuning as the core product. "
    "agent/app-layer: uses OpenAI/Anthropic/Gemini/Llama/etc. as substrate; value is workflow, "
    "data connectors, UI, automation. "
    "not-material: \"AI-powered\" as a minor feature only. "
    "Return ONLY the label. No extra text."
)

_SYS_ONE_LINER = (
    "You are a Venture Capital analyst. Write a precise one-line description of a startup based "
    "on their website. Focus on the main value proposition for their clients. "
    "Return ONLY one or two sentences in English."
)


def gemini_classify(system_instruction, prompt, max_tokens=20, max_retries=5):
    """Call Gemini with exponential backoff on 429. Returns cleaned text or None."""
    payload = {
        "contents": [{"parts": [{"text": f"{system_instruction}\n\n{prompt}"}]}],
        "generationConfig": {
            "temperature": 0,
            "maxOutputTokens": max_tokens,
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }
    for attempt in range(max_retries):
        try:
            r = requests.post(GEMINI_URL, json=payload, timeout=30)
            if r.status_code == 200:
                text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                return text.strip().replace(".", "").replace("#", "").replace("*", "")
            elif r.status_code == 429:
                wait = (2 ** attempt) + random.random()
                time.sleep(wait)
            else:
                print(f"Gemini {r.status_code}: {r.text[:100]}")
                return None
        except Exception as e:
            print(f"Gemini error: {e}")
            return None
    return None


def classify_vertical(one_liner, url):
    prompt = f"One liner: {one_liner or 'N/A'}\nWebsite: {url or 'N/A'}"
    return gemini_classify(_SYS_VERTICAL, prompt, max_tokens=20)


def classify_subsegment(one_liner, vertical, url):
    prompt = (
        f"One liner: {one_liner or 'N/A'}\n"
        f"Vertical: {vertical or 'N/A'}\n"
        f"Website: {url or 'N/A'}"
    )
    return gemini_classify(_SYS_SUBSEGMENT, prompt, max_tokens=30)


def classify_business_model(one_liner, url):
    prompt = f"One liner: {one_liner or 'N/A'}\nWebsite: {url or 'N/A'}"
    return gemini_classify(_SYS_BUSINESS_MODEL, prompt, max_tokens=10)


def classify_ai_depth(one_liner, url):
    prompt = f"One liner: {one_liner or 'N/A'}\nWebsite: {url or 'N/A'}"
    return gemini_classify(_SYS_AI_DEPTH, prompt, max_tokens=20)


def generate_one_liner(url):
    prompt = f"Website: {url}"
    return gemini_classify(_SYS_ONE_LINER, prompt, max_tokens=80)
