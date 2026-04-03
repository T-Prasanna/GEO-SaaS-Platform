# GEO Audit Tool — Villion Competency Assessment

A full-stack prototype that audits any public webpage for **Generative Engine Optimization (GEO)** readiness — extracting structured page data, scoring AI citation potential, and recommending a JSON-LD schema block to improve visibility in AI search engines like ChatGPT, Google AI Overview, and Perplexity.

---

## Live Demo

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`
- API Docs (Swagger): `http://localhost:8000/docs`

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│                   Next.js Frontend                   │
│         (React 18, TypeScript, App Router)           │
│  - URL input → POST /audit → renders audit result   │
└─────────────────────┬───────────────────────────────┘
                      │ HTTP POST /audit
┌─────────────────────▼───────────────────────────────┐
│                  FastAPI Backend                      │
│                                                       │
│  1. Pydantic validates URL input                     │
│  2. httpx scrapes the page (async)                   │
│  3. BeautifulSoup extracts title, meta, headings,    │
│     images, body text                                │
│  4. Deterministic scorer → GEO readiness score       │
│  5. LLM (GPT-4o-mini) → JSON-LD recommendation      │
│     └─ Falls back to rule-based logic if no quota    │
│  6. Returns structured AuditResponse                 │
└─────────────────────────────────────────────────────┘
```

### Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.14, FastAPI, uvicorn |
| Scraping | httpx (async), BeautifulSoup4 |
| Validation | Pydantic v2 |
| LLM | OpenAI GPT-4o-mini (with rule-based fallback) |
| Frontend | Next.js 14, React 18, TypeScript |
| Styling | Pure CSS (globals.css) |

---

## Setup Instructions

### Prerequisites
- Python 3.11+
- Node.js 18+
- OpenAI API key (optional — falls back to rule-based if missing/quota exceeded)

---

### Backend Setup

```bash
# 1. Navigate to backend
cd "GEO SaaS Platform/backend"

# 2. Create virtual environment
python -m venv venv

# 3. Activate (Windows PowerShell)
.\venv\Scripts\Activate.ps1

# 4. Install dependencies
pip install -r requirements.txt

# 5. Create .env file
copy .env.example .env
# Open .env and set: OPENAI_API_KEY=sk-proj-your-key-here

# 6. Start server
uvicorn main:app --reload
```

Backend runs at → `http://localhost:8000`
Swagger docs at → `http://localhost:8000/docs`

---

### Frontend Setup

```bash
# 1. Navigate to frontend
cd "GEO SaaS Platform/frontend"

# 2. Create env file
copy .env.local.example .env.local

# 3. Install dependencies
npm install

# 4. Start dev server
npm run dev
```

Frontend runs at → `http://localhost:3000`

---

### API Usage

```bash
curl -X POST http://localhost:8000/audit \
  -H "Content-Type: application/json" \
  -d '{"url": "https://blog.hubspot.com/marketing/what-is-seo"}'
```

**Response:**
```json
{
  "url": "https://blog.hubspot.com/marketing/what-is-seo",
  "title": "Improve Your SEO With These Best Practices...",
  "meta_description": "Learn what SEO is...",
  "headings": ["What is SEO?", "How does SEO work?", ...],
  "image_urls": ["https://..."],
  "schema_type": "Article",
  "json_ld_recommendation": {
    "@context": "https://schema.org",
    "@type": "Article",
    "headline": "...",
    ...
  },
  "geo_readiness_score": 100,
  "geo_readiness_notes": ["Page has strong GEO fundamentals..."]
}
```

---

## Design Decision Log

### Step 1 — Breaking Down the Problem

The core problem is: *given a URL, what structured data should this page have to be cited by AI search engines?*

I broke it into three sub-problems:
1. **Data extraction** — reliably get page content from any public URL
2. **GEO scoring** — objectively measure how AI-ready the page is
3. **Schema recommendation** — suggest the right JSON-LD block

Each sub-problem has a different optimal solution, which drove the hybrid LLM + deterministic architecture.

---

### Step 2 — Scraping Approach

**Options considered:**
- `requests` + BeautifulSoup — simple, synchronous
- `httpx` + BeautifulSoup — async, faster, better for FastAPI
- Playwright — full browser rendering, handles JS-heavy SPAs

**Decision: httpx + BeautifulSoup**

Playwright was overkill for this prototype — it requires a browser binary, is slower to start, and most public pages render key metadata server-side. httpx is async-native which pairs well with FastAPI's async endpoint. BeautifulSoup is battle-tested for HTML parsing.

**Trade-off acknowledged:** JS-rendered pages (React SPAs) may return empty content. Playwright would solve this but adds significant complexity. For a production system, I would add a Playwright fallback when BeautifulSoup returns empty headings/body.

---

### Step 3 — GEO Readiness Scoring (Deterministic)

**Decision: Rule-based, not LLM**

The scoring checks five objective, binary signals:
- Title present (+20)
- Meta description present (+20)
- Headings present (+20)
- Images present (+10)
- Sufficient body text >500 chars (+30)

These are factual checks — there is no ambiguity. Using an LLM here would add latency, cost, and non-determinism for zero benefit. A page either has a title or it doesn't.

This is a deliberate architectural choice: **use LLMs where semantic understanding is needed, use deterministic logic where objective measurement suffices.**

---

### Step 4 — Schema Recommendation (LLM)

**Options considered:**
- Pure rule-based keyword matching (fast, free, limited)
- LLM with structured output (slower, costs money, semantically accurate)

**Decision: LLM primary, rule-based fallback**

Schema selection requires semantic understanding. Consider:
- A page titled "Stripe" could be `Organization` or `SoftwareApplication`
- A page about "Apple" could be `Organization` or `Product`
- A blog post could be `Article` or `HowTo` or `FAQPage`

Rule-based keyword matching gets this wrong frequently. GPT-4o-mini with `response_format: json_object` reliably picks the correct schema type and populates fields from page context.

**Why GPT-4o-mini specifically:**
- Cheaper than GPT-4o (~10x cost reduction)
- Fast enough for a synchronous API call (~1-2s)
- JSON mode ensures parseable output every time
- Sufficient reasoning for schema classification

**Where I intentionally did NOT use LLM:**
- Scraping (deterministic HTML parsing)
- GEO scoring (objective binary checks)
- URL validation (Pydantic handles this)
- Error handling (deterministic logic)

**Fallback design:** If OpenAI quota is exceeded or key is missing, the system falls back to keyword-based rule logic. This ensures the API always returns a useful result — degraded quality, not a failure.

---

### Step 5 — API Design

**Decision: Single POST /audit endpoint**

A single endpoint keeps the API surface minimal and easy to demo. The request/response models use Pydantic v2 for automatic validation, serialization, and OpenAPI documentation generation.

`HttpUrl` type on the request model gives free URL validation — malformed URLs return a 422 with a clear error message before any scraping happens.

---

### Step 6 — Frontend

**Options considered:**
- Pure HTML/JS — fastest to build, not impressive
- React (Vite) — good but no SSR
- Next.js App Router — production-grade, matches Villion's likely stack

**Decision: Next.js 14 with App Router**

Next.js is the industry standard for React applications and aligns with Villion's product environment. The App Router with `"use client"` directive keeps the audit page fully client-side (appropriate since it's a dynamic tool, not static content).

CSS is kept in a single `globals.css` — no Tailwind or CSS-in-JS to avoid hydration issues and keep the setup simple for a 2-day prototype.

---

## Scale-Up Architecture (50+ Pages)

If this system needed to audit an entire website instead of a single URL, I would redesign as follows:

### Multi-Agent Pipeline

```
Orchestrator Agent
├── URL Discovery Agent (sitemap.xml / crawl)
├── Scraper Workers (parallel, N workers)
│   ├── Worker 1 → scrape + score page
│   ├── Worker 2 → scrape + score page
│   └── Worker N → scrape + score page
├── LLM Schema Agent (batched, rate-limited)
│   └── Processes scraped pages in batches of 10
├── Aggregator Agent
│   └── Combines results, detects site-wide patterns
└── Report Generator
    └── Outputs full-site GEO audit report
```

### Key Design Decisions at Scale

**Parallel scraping:** Use `asyncio.gather()` or a task queue (Celery + Redis) to scrape pages concurrently. httpx handles async natively so 50 pages could be scraped in ~5-10 seconds vs 50+ seconds sequentially.

**LLM batching:** GPT-4o-mini has rate limits. Batch schema recommendations in groups of 10, with exponential backoff on 429 errors. For pages with similar content (e.g., all blog posts), reuse the same schema template — only call the LLM for unique page types.

**Where LLMs add value at scale:** Site-wide pattern detection ("this site has 40 product pages with no Product schema"), generating a natural language audit summary for the client, and detecting schema inconsistencies across pages.

**Where deterministic logic is better at scale:** URL deduplication, sitemap parsing, scoring (same binary checks), rate limit detection, retry logic.

**Failure handling:** Each page audit is independent. A failed scrape on page 23 should not block pages 24-50. Use a dead letter queue for failed URLs and retry with Playwright if httpx returns empty content.

**Storage:** Store results in PostgreSQL (structured audit data) with a job queue pattern — client submits a domain, gets a job ID, polls for completion.

---

## Assumptions and Known Limitations

### Assumptions
- Target pages are publicly accessible without authentication
- Pages render key metadata (title, meta, headings) server-side
- The OpenAI API key has sufficient quota for LLM recommendations
- The frontend and backend run on the same machine (localhost)

### Known Limitations

| Limitation | Impact | Fix with more time |
|---|---|---|
| JS-rendered SPAs return empty content | Pages built with React/Vue/Angular may have no headings/body | Add Playwright fallback for empty scrapes |
| Rule-based fallback is less accurate | Schema type may be wrong without LLM | Fine-tune keyword rules or use a local LLM |
| No caching | Same URL audited twice makes two full scrape+LLM calls | Add Redis cache with 1-hour TTL |
| Single URL only | Cannot audit an entire site | Add sitemap crawler + job queue |
| No auth on API | Anyone can call /audit endpoint | Add API key middleware |
| Image URLs may be relative | Some images won't display in frontend | Resolve relative URLs against base URL |
| Rate limiting on target sites | Aggressive scraping may get blocked | Add rotating user agents + delays |
| OpenAI dependency | If OpenAI is down, LLM path fails | Rule-based fallback already handles this |

### Biggest Weakness
The current implementation makes a **synchronous LLM call inside the API request**, meaning the client waits 1-3 seconds for OpenAI to respond. For a production system, this should be moved to a background task with a webhook or polling pattern, especially when auditing multiple pages.

---

## Project Structure

```
GEO SaaS Platform/
├── backend/
│   ├── main.py              # FastAPI app, scraper, scorer, LLM
│   ├── requirements.txt     # Python dependencies
│   ├── .env.example         # Environment variable template
│   └── .env                 # Your actual API key (gitignored)
└── frontend/
    ├── src/app/
    │   ├── page.tsx          # Main audit UI
    │   ├── layout.tsx        # Root layout
    │   └── globals.css       # All styles
    ├── package.json
    ├── tsconfig.json
    ├── next.config.js
    └── .env.local            # Frontend env vars
```

---

## How JSON-LD Supports Villion's GEO Vision

AI search engines like ChatGPT Browse, Google AI Overview, and Perplexity parse structured data to understand page context and decide what to cite. A page with a proper `Article` JSON-LD block signals:

- **What the content is** (`@type: Article`)
- **Who wrote it** (`author`)
- **When it was published** (`datePublished`)
- **What it's about** (`headline`, `description`)

Without this, AI engines must infer context from raw HTML — which is less reliable and reduces citation probability. Villion's platform automates this gap at scale, turning unstructured pages into AI-citation-ready content.

This prototype demonstrates the core audit loop: **detect → score → recommend → implement**.
