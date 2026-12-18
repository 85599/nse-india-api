# 📈 NSE India API

[![CI](https://img.shields.io/badge/CI-pytest%20%2B%20ruff-brightgreen)](#)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-OpenAPI%203-009688)](https://fastapi.tiangolo.com/)
[![Docker Hub](https://img.shields.io/badge/Docker%20Hub-callmejainsahab%2Fnse--india--api-2496ED?logo=docker&logoColor=white)](https://hub.docker.com/r/callmejainsahab/nse-india-api)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> **Self-hosted REST API & async Python SDK for live [nseindia.in](https://www.nseindia.in/) market data** — with built-in **20-second rate-limit protection** and **TTL caching** so your IP never gets blocked.

![NSE India API Swagger UI](docs/swagger-preview.png)

---

## ✨ Why Use This?

- **Built for `nseindia.in` (NextApi v2)** — Works with NSE's modern endpoints where legacy `.com` scrapers break.
- **Anti-Ban 20s Rate Limiter + Cache** — Enforces a configurable `20s` cooldown between live NSE requests, queues concurrent calls cleanly, and serves cached hits in `<1ms`.
- **Complete Market Coverage** — Live quotes, order book, indices, option chain (with auto-resolved expiry & **PCR**), FII/DII, gainers/losers, ETFs, SGBs, SME, IPOs & corporate filings.
- **REST + Python SDK + CLI** — Run as a FastAPI microservice (with Swagger UI at `/docs`), deploy via Docker, or import `NSEClient` directly in Python.
- **Zero Paid API Keys** — Free, open-source, MIT-licensed, and ready for bots, screeners, dashboards, and algo research.

---

## 🚀 Quick Start

```bash
git clone https://github.com/85599/nse-india-api.git
cd nse-india-api
pip install -e .

# Start the API server (default 20s upstream rate-limit interval)
nse-api serve
```

Open **Swagger Docs**: `http://localhost:8000/docs`

**Or run instantly with Docker Hub (no clone needed):**

```bash
docker run -d -p 8000:8000 --name nse-api callmejainsahab/nse-india-api:latest
```

Or with Docker Compose:

```bash
docker compose up -d
```

---

## ⚡ How to Use

### 1. REST API (cURL / Any Language)

```bash
# Live equity quote + order book
curl http://localhost:8000/api/v1/equity/quote/RELIANCE

# NIFTY Option Chain (auto-picks nearest expiry + computes PCR)
curl http://localhost:8000/api/v1/derivatives/option-chain/NIFTY

# Market status, FII/DII & top gainers
curl http://localhost:8000/api/v1/market/status
curl http://localhost:8000/api/v1/market/fii-dii
curl "http://localhost:8000/api/v1/market/gainers-losers?side=gainers"
```

### 2. Python SDK

```python
from nse_api import NSEClient

with NSEClient(rate_limit_interval=20.0, cache_ttl=20.0) as nse:
    quote = nse.get_quote("RELIANCE")
    oc = nse.get_option_chain("NIFTY")
    print("PCR (OI):", oc["summary"]["pcr_oi"])
```

### 3. CLI

```bash
nse-api quote RELIANCE
nse-api option-chain NIFTY
```

---

## 📡 API Endpoints (`/api/v1`)

| Category | Endpoints |
|---|---|
| **Market** | `/market/status`, `/market/turnover`, `/market/turnover-summary`, `/market/statistics`, `/market/gift-nifty`, `/market/holidays`, `/market/fii-dii`, `/market/gainers-losers`, `/market/top-ten`, `/market/most-active`, `/market/52-week`, `/market/pre-open`, `/market/large-deals`, `/market/block-deals` |
| **Equities** | `/equity/symbols`, `/equity/search?q=`, `/equity/quote/{symbol}`, `/equity/meta/{symbol}`, `/equity/chart/{symbol}`, `/equity/etfs`, `/equity/sgb`, `/equity/sme` |
| **Indices** | `/indices`, `/indices/list`, `/indices/constituents?index=NIFTY 50`, `/indices/advance-decline`, `/indices/chart` |
| **Derivatives** | `/derivatives/option-chain/{symbol}`, `/derivatives/option-chain/{symbol}/contracts`, `/derivatives/active-contracts`, `/derivatives/oi-spurts` |
| **Corporate & IPO** | `/corporate/actions`, `/corporate/announcements`, `/corporate/board-meetings`, `/corporate/financial-results`, `/corporate/insider-trading`, `/corporate/event-calendar`, `/corporate/circulars`, `/corporate/ipo`, `/corporate/ipo-tracker`, `/corporate/listings` |
| **System** | `/health`, `/api/v1/cache/stats`, `/api/v1/cache/clear` |

---

## 🛡️ Rate Limiting & Caching (20s Interval)

- **Default:** `NSE_RATE_LIMIT_INTERVAL=20.0` seconds between live requests to `nseindia.in`, paired with `NSE_CACHE_TTL=20.0` seconds in-memory caching.
- **Response Headers:** Every API response includes `X-Cache` (`HIT`/`MISS`), `X-RateLimit-Interval`, and `X-RateLimit-Waited`.
- **Configurable via `.env`:** Copy `.env.example` to `.env` to tune intervals, static TTL (`3600s`), queuing vs `429` fast-fail (`NSE_QUEUE_REQUESTS=false`), or optional `NSE_API_KEY` protection.

---

## ⚠️ Disclaimer

This project fetches publicly available data from NSE India for educational and research purposes. Please respect NSE's terms of use and avoid aggressive polling.

## 📄 License

[MIT](LICENSE)
