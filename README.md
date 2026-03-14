# DevScope — Developer Profile Analyzer

Analyze developer profiles across **LeetCode** and **HackerRank**. Generates instant scoring, risk analysis, classification, and recruiter-ready executive summaries.

## Features

- **Multi-platform analysis** — LeetCode GraphQL API + HackerRank REST/scraping
- **Scoring engine** — Weighted formula across problems, contests, skills, activity, badges
- **Risk engine** — Flags gaps like low activity, missing certifications
- **Classification** — Tier-based developer categorization (Beginner → Contest-Oriented)
- **Executive summary** — Deterministic, recruiter-style natural language summary
- **Dashboard** — Glassmorphism UI with Chart.js radar visualizations

## Quick Start

### 1. Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

pip install -r requirements.txt

# Copy and configure environment variables
copy .env.example .env       # Windows
# cp .env.example .env       # macOS/Linux

python run.py
```

Server starts at `http://127.0.0.1:8000`.

### 2. Frontend

Open `frontend/index.html` in your browser (e.g., via Live Server on port 5500).

> **Note:** Make sure the `DEVSCOPE_CORS_ORIGINS` in `.env` includes your frontend origin.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DEVSCOPE_CORS_ORIGINS` | `http://localhost:5500,http://127.0.0.1:5500` | Comma-separated allowed origins |
| `DEVSCOPE_HOST` | `127.0.0.1` | Server bind address |
| `DEVSCOPE_PORT` | `8000` | Server port |
| `DEVSCOPE_REQUEST_TIMEOUT` | `15` | External API timeout (seconds) |
| `DEVSCOPE_DEBUG` | `false` | Enable debug mode |
| `DEVSCOPE_LOG_LEVEL` | `INFO` | Logging level |

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Liveness probe |
| `POST` | `/analyze` | Full profile analysis (rate-limited: 20/min) |

## Tech Stack

- **Backend:** FastAPI, Uvicorn, httpx, Pydantic, slowapi, BeautifulSoup4
- **Frontend:** Tailwind CSS, Chart.js, GSAP, Vanilla Tilt
