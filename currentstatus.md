# Sacho? Project — Current Status

**Report date:** 2026-12-10  
**Repository branch:** `main`  
**Assessment:** Working prototype / early MVP; not production-ready

This report reflects the checked-in source and local configuration at the time of review. API secrets are intentionally not included. External NVIDIA and Tavily credentials were not used for live requests, so their validity, quota, and model compatibility are unverified.

## Executive summary

Sacho? is a Nepal-focused fact-checking application. Users can submit text, a URL, or an image; the backend extracts factual claims, searches for evidence, generates a structured report, and stores the result in SQLite. English and Nepali are represented in the API and interface.

The project is **not exclusively a holiday checker**. It has a general claim-investigation pipeline, with additional special handling for Nepal public-holiday and weekly-holiday questions. That specialized path resolves relative dates such as “today” and “tomorrow” and prioritizes official Nepal government domains.

The core backend and frontend build successfully, and the backend test suite passes. Important gaps remain before relying on it for public or production use:

- The backend registers the image-upload route twice.
- Image OCR is not currently available in the checked local environment: `NVIDIA_VISION_MODEL` is unset and Tesseract is not on `PATH`.
- The frontend lint script fails because ESLint is not installed or declared in the frontend dependencies.
- There is no verified live end-to-end investigation using real NVIDIA and Tavily requests.
- The project documents a DNS-rebinding limitation, and the backend has no visible authentication or rate limiting.

## What is implemented

### User-facing application

- React 18 application built with Vite and Tailwind CSS.
- Main views: home, new investigation, investigation report, and investigation history.
- Input types supported by the UI and backend: text, URL, and image.
- English and Nepali language selection.
- Investigation status display and polling while work is in progress.
- A mock/demo mode backed by sample JSON reports and browser `localStorage`. It is enabled only when `VITE_USE_MOCK=true`; otherwise the frontend calls the backend at `http://localhost:8000` by default.
- UI example prompts include general claims and a Nepal public-holiday example.

See [frontend/](frontend/), [frontend/src/services/api.js](frontend/src/services/api.js), and [frontend/src/pages/Investigate.jsx](frontend/src/pages/Investigate.jsx).

### Backend workflow

FastAPI exposes:

- `GET /api/health`
- `POST /api/investigate/text`
- `POST /api/investigate/url`
- `POST /api/investigate/image`
- `GET /api/investigations`
- `GET /api/investigations/{investigation_id}`

Investigations are processed through extraction, research, analysis, reporting, and completion stages. Results, claims, and evidence are stored in SQLite. The API accepts English (`en`) and Nepali (`ne`); text is limited to 5,000 characters, and image uploads are limited to 5 MB.

See [backend/app/api/routes.py](backend/app/api/routes.py), [backend/app/services/pipeline.py](backend/app/services/pipeline.py), [backend/app/database/db.py](backend/app/database/db.py), and [backend/app/schemas/investigation.py](backend/app/schemas/investigation.py).

### AI and evidence gathering

- The implementation uses the OpenAI Python client against an NVIDIA OpenAI-compatible API endpoint for structured model responses.
- Tavily is used for web search; up to five sources are considered per claim, and retrieved pages are fetched for evidence.
- The report schema includes verdicts (`TRUE`, `FALSE`, `MISLEADING`, `UNVERIFIED`), confidence, explanations, evidence provenance, and limitations.
- Untrusted input is delimited in prompts. The code includes retries and user-facing pipeline errors.
- Holiday questions receive special Nepal-focused search context, including official domains such as `moha.gov.np`, `rajpatra.dop.gov.np`, and `opmcm.gov.np`.

See [backend/app/agents/](backend/app/agents/) and [backend/tests/test_tavily_search.py](backend/tests/test_tavily_search.py).

### URL and image handling

- URL fetching restricts schemes and ports, checks DNS-resolved addresses, revalidates redirect targets, limits redirects and response size, and extracts article text.
- Image uploads are checked against JPEG/PNG/WebP magic bytes, capped at 5 MB, decoded and resized in memory, and not saved as uploaded files.
- Image text extraction tries NVIDIA vision when `NVIDIA_VISION_MODEL` is configured, then falls back to local Tesseract OCR.
- The repository README already records DNS-rebinding protection as a known limitation because DNS validation is not pinned to the eventual socket connection.

See [backend/app/services/safe_fetch.py](backend/app/services/safe_fetch.py), [backend/app/services/image_reader.py](backend/app/services/image_reader.py), and [README.md](README.md).

## Holiday-specific behavior

The project includes explicit rules for certain Nepal holiday questions:

- Relative “today” and “tomorrow” questions can be normalized to a Nepal-local date and weekday.
- General public-holiday questions default to Nepal unless the wording points to another institution or location.
- Search terms are augmented with the date and Nepal government holiday context.
- Weekly holiday questions receive separate government-office/weekend context.
- Tests cover date-bound holiday questions and official-domain search preferences.

This is useful for holiday misinformation but is a specialized branch of a broader fact-checking product. It should not be treated as proof that every institution, province, school, bank, or employer follows the national government schedule. The current special handling deliberately avoids assuming that.

## Current local setup and operating status

- The backend `.env` file is present. The required NVIDIA key, NVIDIA model, and Tavily key were found to be non-empty; their values are not recorded here and their validity has not been tested.
- `NVIDIA_VISION_MODEL` is empty. Since Tesseract is also not found on the current `PATH`, image text extraction is not ready in this environment. Configure a compatible vision model or install Tesseract with English and Nepali language data.
- The backend has an isolated Python 3.11 `.venv`. The `openai` package is present there. It was also installed into the global Python 3.11 interpreter because the bare `uvicorn` command resolved to that interpreter on this machine.
- At the time of this check, neither `http://127.0.0.1:8000` nor `http://127.0.0.1:5173` was responding. A prior local health smoke test returned `{"status":"ok"}` on a temporary backend port; the test server was stopped afterward.
- `.env` is ignored by Git. Do not put secret values in this report or commit them.

### Run locally on Windows PowerShell

From the repository root:

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

In another terminal:

```powershell
cd frontend
npm run dev
```

The backend API documentation is available at `http://127.0.0.1:8000/docs` while the backend is running. The frontend defaults to the backend at `http://localhost:8000`.

## Validation performed for this report

| Check | Result |
|---|---|
| Backend tests (`python -m pytest -q` using `.venv`) | **Passed: 31 tests** |
| Frontend production build (`npm run build`) | **Passed** |
| Frontend lint (`npm run lint`) | **Not run successfully:** `eslint` command is not recognized; no local ESLint executable is installed |
| Backend health endpoint | A prior local smoke test returned `{"status":"ok"}`; no server is currently running on the default port |
| Live NVIDIA/Tavily investigation | **Not verified**; no live provider request was made |

The frontend package currently defines `dev`, `build`, `lint`, and `preview` scripts, but no frontend test script. ESLint is absent from the declared frontend dependencies, so the existing lint script cannot currently run in this checkout.

## Findings and improvement priorities

### Fix first

1. **Remove the duplicate image route.** `POST /api/investigate/image` and its handler are defined twice in [backend/app/api/routes.py](backend/app/api/routes.py). Keep one registration and add a focused route test to prevent recurrence.
2. **Make image support operational.** Configure and test a compatible NVIDIA vision model, or install Tesseract with both `eng` and `nep` trained data. Until then, image submissions can fail during OCR.
3. **Restore frontend linting.** Add and configure ESLint as a declared development dependency, or remove/change the lint script if linting is not intended. Then run it and resolve actual findings.
4. **Verify real provider integration.** Using valid credentials and a known compatible model, test text investigation end-to-end, then URL and image flows. Check failure behavior for invalid keys, quota limits, provider errors, and empty search results. Do not infer this from the health endpoint: `/api/health` currently reports application liveness, not provider readiness.
5. **Align AI documentation and dependencies.** Some documentation describes Gemini/`google-genai`, while the implementation uses `openai.OpenAI` with NVIDIA. The module name `gemini_client.py` is also misleading. Update naming, docs, and unused dependencies so the actual provider is clear.

### Before public deployment

- Add authentication/authorization if investigations or history are not intended to be public, plus request rate limits and abuse controls.
- Decide on retention, deletion, and privacy handling for submitted claims and stored reports.
- Move long-running investigations from in-process FastAPI background tasks to a durable job queue if restarts, load, or reliable retry/recovery matter.
- Add provider readiness/configuration checks, structured operational logs/metrics, and clear deployment configuration.
- Address the documented DNS-rebinding limitation in URL fetching before treating it as production-grade SSRF protection.
- Add automated API integration tests and frontend component or browser-level tests. Current backend tests passing does not prove that the configured external providers work.
- Review confidence language and source quality. Model confidence is explicitly not a calibrated probability; keep that visible to users and avoid presenting AI output as authoritative without human review.
- Add pagination and retention controls for investigation history as the database grows.

### Product direction

- Decide whether the product is a **general Nepal-focused fact checker** or a **holiday-information checker**. The current code supports general claims, while holidays receive targeted heuristics and are prominent in examples and tests.
- If holidays are the core product, prioritize a reliable, date-versioned official calendar and explicit handling of jurisdiction, institution, and source publication dates.
- If general fact checking is the core product, expand evaluation coverage beyond holidays, include representative Nepali/English claims and source types, and measure verdict quality before broadening public use.

## Repository state

The working tree was already modified during the backend startup fix: [backend/requirements.txt](backend/requirements.txt), [backend/app/agents/gemini_client.py](backend/app/agents/gemini_client.py), and [backend/README.md](backend/README.md) are changed and uncommitted. This report is a new project-root file. No commit was created.

