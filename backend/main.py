from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, HttpUrl
import httpx
from bs4 import BeautifulSoup
import json
import os
from openai import OpenAI
from dotenv import load_dotenv
import traceback

load_dotenv()

app = FastAPI(
    title="GEO Audit API",
    description="Analyzes a webpage for GEO-ready structured data opportunities.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


# ---------- Models ----------

class AuditRequest(BaseModel):
    url: HttpUrl


class AuditResponse(BaseModel):
    url: str
    title: str
    meta_description: str
    headings: list[str]
    image_urls: list[str]
    json_ld_recommendation: dict
    schema_type: str
    geo_readiness_score: int  # 0-100
    geo_readiness_notes: list[str]


# ---------- Scraper ----------

async def scrape_page(url: str) -> dict:
    headers = {"User-Agent": "Mozilla/5.0 (GEO-Audit-Bot/1.0)"}
    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as http:
        try:
            resp = await http.get(url, headers=headers)
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=422, detail=f"Page returned HTTP {e.response.status_code}")
        except httpx.RequestError as e:
            raise HTTPException(status_code=422, detail=f"Could not reach URL: {e}")

    soup = BeautifulSoup(resp.text, "html.parser")

    title = soup.title.string.strip() if soup.title else ""
    meta_tag = soup.find("meta", attrs={"name": "description"})
    meta_desc = meta_tag["content"].strip() if meta_tag and meta_tag.get("content") else ""

    headings = [
        tag.get_text(strip=True)
        for tag in soup.find_all(["h1", "h2", "h3"])
        if tag.get_text(strip=True)
    ][:10]

    images = [
        img["src"] for img in soup.find_all("img", src=True)
        if img["src"].startswith("http")
    ][:5]

    # Grab visible body text for LLM context (trimmed)
    body_text = " ".join(soup.stripped_strings)[:3000]

    return {
        "title": title,
        "meta_description": meta_desc,
        "headings": headings,
        "image_urls": images,
        "body_text": body_text,
    }


# ---------- LLM Schema Recommendation ----------

# ---------- Rule-based fallback schema ----------

def rule_based_schema(page_data: dict, url: str) -> dict:
    title = page_data["title"]
    description = page_data["meta_description"]
    text = (title + " " + description + " " + page_data["body_text"]).lower()

    # Detect schema type from keywords
    if any(w in text for w in ["blog", "article", "post", "guide", "how to", "what is", "tips"]):
        schema_type = "Article"
        json_ld = {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": title,
            "description": description,
            "url": url,
            "image": page_data["image_urls"][0] if page_data["image_urls"] else "",
        }
    elif any(w in text for w in ["product", "buy", "price", "shop", "cart", "order"]):
        schema_type = "Product"
        json_ld = {
            "@context": "https://schema.org",
            "@type": "Product",
            "name": title,
            "description": description,
            "url": url,
            "image": page_data["image_urls"][0] if page_data["image_urls"] else "",
        }
    elif any(w in text for w in ["software", "saas", "app", "platform", "tool", "dashboard", "api"]):
        schema_type = "SoftwareApplication"
        json_ld = {
            "@context": "https://schema.org",
            "@type": "SoftwareApplication",
            "name": title,
            "description": description,
            "url": url,
            "applicationCategory": "WebApplication",
        }
    elif any(w in text for w in ["faq", "frequently asked", "questions", "answers"]):
        schema_type = "FAQPage"
        json_ld = {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "name": title,
            "description": description,
            "url": url,
        }
    else:
        schema_type = "Organization"
        json_ld = {
            "@context": "https://schema.org",
            "@type": "Organization",
            "name": title,
            "description": description,
            "url": url,
            "logo": page_data["image_urls"][0] if page_data["image_urls"] else "",
        }

    return {"schema_type": schema_type, "json_ld": json_ld}


def generate_schema_recommendation(page_data: dict, url: str) -> dict:
    """
    Tries GPT-4o-mini first for semantic schema recommendation.
    Falls back to rule-based logic if OpenAI key is missing or quota exceeded.
    """
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key or api_key.startswith("sk-your"):
        return rule_based_schema(page_data, url)

    prompt = f"""You are a structured data expert for GEO (Generative Engine Optimization).
Given the following webpage data, return a JSON object with two keys:
1. \"schema_type\": the most appropriate Schema.org type (e.g. \"Organization\", \"Product\", \"Article\", \"SoftwareApplication\", \"FAQPage\")
2. \"json_ld\": a complete, valid JSON-LD object using that schema type, populated with real values from the page data.

Webpage URL: {url}
Title: {page_data['title']}
Meta Description: {page_data['meta_description']}
Headings: {json.dumps(page_data['headings'])}
Body excerpt: {page_data['body_text'][:1500]}

Return ONLY valid JSON. No markdown, no explanation."""

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        content = response.choices[0].message.content
        return json.loads(content)
    except Exception:
        # Fallback to rule-based if OpenAI fails (quota, network, etc.)
        return rule_based_schema(page_data, url)


# ---------- GEO Readiness Scorer (deterministic) ----------
# Rule-based scoring is intentionally kept deterministic here.
# These are objective, binary checks — no LLM needed.

def score_geo_readiness(page_data: dict) -> tuple[int, list[str]]:
    score = 0
    notes = []

    if page_data["title"]:
        score += 20
    else:
        notes.append("Missing page title — critical for AI citation.")

    if page_data["meta_description"]:
        score += 20
    else:
        notes.append("Missing meta description — AI engines use this for summaries.")

    if page_data["headings"]:
        score += 20
    else:
        notes.append("No headings detected — structured headings improve AI parsing.")

    if page_data["image_urls"]:
        score += 10
    else:
        notes.append("No images found — visual content signals richness.")

    if len(page_data["body_text"]) > 500:
        score += 30
    else:
        notes.append("Thin content — AI engines prefer substantive pages.")

    if score == 100:
        notes.append("Page has strong GEO fundamentals. Add JSON-LD to maximize citation potential.")

    return score, notes


# ---------- Endpoint ----------

@app.post("/audit", response_model=AuditResponse, summary="Audit a webpage for GEO readiness")
async def audit(request: AuditRequest):
    try:
        url = str(request.url)
        page_data = await scrape_page(url)
        score, notes = score_geo_readiness(page_data)
        llm_result = generate_schema_recommendation(page_data, url)

        return AuditResponse(
            url=url,
            title=page_data["title"],
            meta_description=page_data["meta_description"],
            headings=page_data["headings"],
            image_urls=page_data["image_urls"],
            json_ld_recommendation=llm_result.get("json_ld", {}),
            schema_type=llm_result.get("schema_type", "Unknown"),
            geo_readiness_score=score,
            geo_readiness_notes=notes,
        )
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
def health():
    return {"status": "ok"}
