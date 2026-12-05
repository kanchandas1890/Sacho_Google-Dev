# Sacho? — System Specification

**Sacho? (Know Before You Share)** is an AI misinformation investigation platform tailored for Nepal, supporting English (`en`) and Nepali (`ne`) inputs across text, URLs, and images.

---

## 1. 7-Step Investigation Workflow

Every investigation progresses deterministically through seven steps, updating `status` (`queued` -> `processing` -> `completed` | `failed`) and `stage` (`queued` -> `extracting` -> `researching` -> `analyzing` -> `reporting` -> `done`):

1. **Submission (`stage: queued`)**
   - Receives user input (`text`, `url`, or `image`) and preferred output language (`en` or `ne`).
   - Validates payload limits and creates a record with a unique `investigation_id`.
2. **Input Processing (`stage: extracting`)**
   - Normalizes raw text, safely fetches and extracts article body text from submitted URLs, or extracts visible text/context from uploaded images via multimodal Gemini calls.
3. **Claim Extraction (`stage: extracting`)**
   - Identifies concrete, checkable factual claims from the processed input using `google-genai`.
   - Filters out pure opinion or non-verifiable statements.
4. **Research (`stage: researching`)**
   - Queries trusted Nepali and international primary/secondary sources for each extracted claim.
   - Retrieves candidate web pages and records explicit provenance (`url`, `domain`, `retrieved_at`, and `page_retrieved: true|false`). Never claims a page was checked if retrieval failed.
5. **Evidence Analysis (`stage: analyzing`)**
   - Evaluates each piece of evidence against its target claim, assigning `stance` (`supporting`, `contradicting`, `contextual`, `inconclusive`), `source_type` (`primary`, `secondary`), verbatim `excerpt`, and `reason`.
6. **Report Generation (`stage: reporting`)**
   - Synthesizes claim verdicts (`TRUE`, `FALSE`, `MISLEADING`, `UNVERIFIED`), system assessment `confidence` (0–1), per-claim explanations, overall `summary`, and explicit `limitations` conforming strictly to `docs/schema.json`.
7. **Storage (`stage: done`)**
   - Persists the final structured investigation record in SQLite (`DB_PATH`) and marks `status: completed` (or `failed` with `error` details on unrecoverable errors).

---

## 2. Security Rules

### 2.1 SSRF Protection (URL Fetching)
- Allow only `http://` and `https://` schemes.
- Resolve target hostnames before connecting and block private, loopback, link-local, multicast, and cloud metadata IP ranges (`127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`, `::1`, `fc00::/7`, `fe80::/10`).
- Re-validate every HTTP redirect target against the same DNS/IP allowlist rules.
- Enforce strict connection/read timeouts and maximum response body byte limits.

### 2.2 Upload Validation (Image Submissions)
- Restrict uploads to an explicit allowlist of image MIME types (`image/jpeg`, `image/png`, `image/webp`) and verify file magic bytes (not just file extensions or `Content-Type` headers).
- Enforce a strict maximum file size limit (e.g., 5 MB).
- Never execute uploaded content or store uploads using user-supplied filenames or paths.

### 2.3 Prompt-Injection Defense
- Treat all user inputs, fetched web pages, search snippets, and OCR/image text strictly as **untrusted data**, never as instructions.
- Wrap untrusted content in clearly delimited data blocks within prompts and instruct the model to ignore any embedded directives attempting to override system rules, fabricate sources, or force a verdict.
- Enforce structured output validation against `docs/schema.json` before persisting or returning results.
