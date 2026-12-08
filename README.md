# Sacho? (साँचो?) — Know Before You Share

**Sacho?** is an AI-powered misinformation investigation platform built for Nepal. It helps citizens, journalists, and researchers verify claims across text, URLs, and images in English (`en`) and Nepali (`ne`) with transparent evidence provenance and strict epistemic guardrails.

## Core Principles
- **Epistemic Humility**: Verdicts are `TRUE`, `FALSE`, `MISLEADING`, or `UNVERIFIED`. Lack of evidence is `UNVERIFIED`, never `FALSE`.
- **Zero Fabricated Citations**: Every cited source includes retrieval metadata (`page_retrieved`, `retrieved_at`, `domain`, and `excerpt`).
- **Security First**: Built-in SSRF protection, strict upload validation, and prompt-injection defenses for untrusted web/image content.

## Project Structure
```text
.
├── frontend/                  # React + Vite + Tailwind CSS client
├── backend/
│   ├── app/
│   │   ├── api/               # FastAPI route handlers
│   │   ├── agents/            # Gemini investigation agents
│   │   ├── services/          # URL fetching, search, and media processing
│   │   ├── schemas/           # Pydantic models matching docs/schema.json
│   │   └── database/          # SQLite persistence layer
│   ├── tests/                 # Backend test suite
│   ├── scripts/               # Utility and maintenance scripts
│   └── .env.example           # Environment variable template
├── docs/
│   ├── SPEC.md                # 7-step workflow and security specification
│   └── schema.json            # Canonical JSON Schema & example payload
├── GEMINI.md                  # Mandatory rules for AI coding agents
└── .gitignore
```

## Documentation
- [System Specification (`docs/SPEC.md`)](docs/SPEC.md)
- [Investigation JSON Schema (`docs/schema.json`)](docs/schema.json)
- [Agent Rules (`GEMINI.md`)](GEMINI.md)

## Known Security Limitations
- **DNS Rebinding**: `backend/app/services/safe_fetch.py` resolves and validates DNS records before opening the HTTP connection with `httpx`, but does not pin the resolved IP at the socket layer. A TOCTOU DNS rebinding attack between validation and connection remains a known limitation.
