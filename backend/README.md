# Sacho? — Backend

FastAPI backend service for **Sacho? (Know Before You Share)** misinformation investigation platform.

## Setup Instructions

From the repository root, run these commands in **PowerShell**:
```powershell
cd backend
py -m venv .venv
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Update `backend/.env` with your NVIDIA and Tavily API keys. The server can start without them, but investigation requests need the relevant keys.

## Running the Server

Start the development server with live reload:
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The service runs at `http://127.0.0.1:8000`.
Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

## API Endpoints

- `GET /api/health`: Health check endpoint.
- `POST /api/investigate/text`: Submit text for investigation (max 5000 characters). Runs pipeline asynchronously in background.
- `GET /api/investigations/{id}`: Fetch status, current stage, and full report when completed.
- `GET /api/investigations`: List previous investigations with summary and first claim verdict.

## Testing with curl

### 1. Health Check
```bash
curl http://127.0.0.1:8000/api/health
```

### 2. Submit Text Investigation
```bash
curl -X POST http://127.0.0.1:8000/api/investigate/text \
  -H "Content-Type: application/json" \
  -d '{"text": "Breaking news: Solar eclipse causes national holiday tomorrow.", "language": "en"}'
```

### 3. Check Investigation Status and Report
```bash
curl http://127.0.0.1:8000/api/investigations/<investigation_id>
```

### 4. List Investigations
```bash
curl http://127.0.0.1:8000/api/investigations
```
