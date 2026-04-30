# Sales Reporting Tool — Windows Setup Guide

A professional sales meeting reporting application built with React (frontend) and FastAPI (backend), featuring an LLM-powered chat interface for meeting intake and intelligent wiki search for client intelligence.

---

## Prerequisites

**System Requirements:**
- Windows 10 or Windows 11
- Administrator access (for npm/pip installation)

**Software Requirements:**
- **Node.js 18+** — [Download](https://nodejs.org/) (includes npm)
- **Python 3.9+** — [Download](https://www.python.org/) (add to PATH during installation)
- **Git** (optional, for cloning) — [Download](https://git-scm.com/)

**Azure Resources:**
- Azure OpenAI resource with an active deployment (e.g., `gpt-4`)
- API endpoint URL (e.g., `https://your-resource.openai.azure.com/`)
- API key from Azure Portal
- Deployment name (must match your Azure deployment)
- API version (e.g., `2025-01-01-preview`)

---

## Quick Start (5-10 minutes)

### Step 1: Verify Prerequisites

Open **PowerShell** and run:

```powershell
node --version
npm --version
python --version
```

All three should show version numbers. If any command fails, install the missing software from the Prerequisites section.

### Step 2: Navigate to Project Root

```powershell
cd "path\to\Sales Reporting Tool"
```

### Step 3: Set Up Backend

**3.1 Install Python dependencies:**

```powershell
cd backend
pip install -r requirements.txt
```

**3.2 Configure Azure OpenAI credentials:**

Create a `.env` file in the `backend` folder with your Azure OpenAI credentials:

```env
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=your-api-key-here
AZURE_OPENAI_DEPLOYMENT=your-deployment-name
AZURE_OPENAI_API_VERSION=2025-01-01-preview
```

Replace placeholders with actual values from your Azure Portal (Azure OpenAI → Deployments + Endpoint).

**3.3 Test backend connectivity:**

```powershell
python -m app.main
```

You should see output like:
```
INFO:     Uvicorn running on http://127.0.0.1:8000
```

If you see an error like `404 - DeploymentNotFound`, verify your `.env` credentials are correct.

Press `Ctrl+C` to stop the server.

### Step 4: Set Up Frontend

**4.1 Install Node dependencies:**

```powershell
cd ..\frontend
npm install
```

**4.2 Start the development server:**

```powershell
npm run dev
```

You should see output like:
```
VITE v5.x.x  ready in 123 ms

➜  Local:   http://localhost:5173/
```

Open http://localhost:5173 in your browser. You should see the Sales Reporting Tool dashboard.

### Step 5: Run Both Servers

Keep both servers running in separate PowerShell windows:

**Terminal 1 (Backend):**
```powershell
cd "path\to\Sales Reporting Tool\backend"
python -m app.main
```

**Terminal 2 (Frontend):**
```powershell
cd "path\to\Sales Reporting Tool\frontend"
npm run dev
```

Open http://localhost:5173 in your browser and start using the application.

---

## Project Structure

```
Sales Reporting Tool/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI application entry point
│   │   ├── models.py            # Pydantic data models
│   │   ├── routes/              # API endpoints
│   │   │   ├── chat.py          # Chat intake & wiki query endpoints
│   │   │   ├── dashboard.py     # Metrics endpoints
│   │   │   └── admin.py         # Admin utilities (reindexing, etc.)
│   │   └── services/
│   │       ├── llm.py           # Azure OpenAI client & chat completions
│   │       ├── wiki_store.py    # Wiki file storage & retrieval
│   │       ├── wiki_search.py   # In-process BM25 search (hot path, ~30 ms)
│   │       ├── qmd_search.py    # Optional external qmd CLI (admin only)
│   ├── data/
│   │   └── wiki/                # Client meeting records (auto-generated)
│   │       ├── [Region]/[Client]/
│   │       │   ├── metadata.json
│   │       │   └── summaries/    # Meeting summaries
│   │       ├── index.md         # Auto-generated wiki index
│   │       ├── log.md           # Auto-generated audit log
│   │       └── schema.md        # Wiki structure rules
│   ├── scripts/
│   │   ├── seed_wiki.py         # Generate sample wiki data
│   │   └── redistribute_wiki.py # Redistribute clients across regions
│   ├── requirements.txt         # Python dependencies
│   └── .env                     # Azure credentials (create this)
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx              # Main React app
│   │   ├── pages/
│   │   │   ├── Dashboard.jsx    # Dashboard view
│   │   │   └── Chat.jsx         # Chat interface
│   │   ├── components/          # Reusable UI components
│   │   ├── api.js               # Backend API client
│   │   └── styles.css           # Application styling
│   ├── package.json             # Node dependencies
│   ├── vite.config.js           # Vite build configuration
│   └── index.html               # HTML entry point
│
├── LLM_README.md                # Azure OpenAI setup details
├── README.md                    # This file
└── PROMPT_ENGINEERING_IMPROVEMENTS.md  # LLM prompt enhancements
```

---

## Common Tasks

### Generate Sample Wiki Data

Populate the wiki with 100 synthetic sample client meetings:

```powershell
cd backend
python scripts/seed_wiki.py
```

This creates realistic meeting records across regions (North America, LATAM, EMEA, APAC) and initializes `index.md` and `log.md`.

### Rebuild Wiki Index & Log

Rebuild the wiki's `index.md` and `log.md` files from existing data:

```powershell
cd backend
python -c "from app.services.wiki_store import WikiStore; WikiStore('data/wiki').rebuild_index_and_log()"
```

### Reindex Wiki Search

The in-process search auto-refreshes whenever wiki files change (it watches
mtimes). To force a manual rebuild from the running server:

```powershell
curl -X POST http://localhost:8000/api/wiki/reindex
```

This rebuilds the in-process BM25 index and best-effort re-runs the optional
external qmd index.

### Build Frontend for Production

```powershell
cd frontend
npm run build
```

Output is in `frontend/dist/`. Deploy this folder to a static hosting service.

---

## Troubleshooting

### Backend Issues

**`ModuleNotFoundError: No module named 'app'`**
- Ensure you're running from the `backend` directory
- Try reinstalling dependencies: `pip install -r requirements.txt`

**`404 - DeploymentNotFound` (Azure OpenAI)**
- Check `.env` file: `AZURE_OPENAI_DEPLOYMENT` must exactly match your Azure deployment name
- Verify the deployment exists in Azure Portal: Azure OpenAI → Deployments
- Check `AZURE_OPENAI_ENDPOINT` includes the trailing slash

**`401` or authentication errors**
- Verify `AZURE_OPENAI_API_KEY` is correct
- Ensure the key is for the correct Azure OpenAI resource
- Keys may rotate; refresh from Azure Portal if needed

**`OSError: [WinError 2] The system cannot find the file specified` (qmd search)**
- This usually means qmd is not installed
- Ensure `npm install` completed successfully in the frontend folder
- Verify `frontend/node_modules/.bin/qmd` exists

### Frontend Issues

**`npm install` fails or hangs**
- Clear npm cache: `npm cache clean --force`
- Delete `node_modules` folder and `package-lock.json`, then try again
- Check your internet connection

**Port 5173 already in use**
- Find and stop the process using the port, or specify a different port: `npm run dev -- --port 3000`

**Blank page or 404 errors**
- Ensure backend is running on `http://localhost:8000`
- Check browser console (F12) for API errors
- Try a full page refresh (Ctrl+Shift+R)

### General Issues

**Firewall or antivirus blocking ports**
- Add exceptions for ports 8000 (backend) and 5173 (frontend)
- Or use Windows Defender exceptions for Node.js and Python

**Line ending issues on Windows**
- If you clone from Git, ensure autocrlf is set: `git config --global core.autocrlf true`
- This converts LF to CRLF on checkout

---

## Environment Variables

### Backend (`.env` file)

| Variable | Required | Example | Notes |
|----------|----------|---------|-------|
| `AZURE_OPENAI_ENDPOINT` | Yes | `https://your-resource.openai.azure.com/` | Include trailing slash |
| `AZURE_OPENAI_API_KEY` | Yes | (your API key) | Keep secret; never commit |
| `AZURE_OPENAI_DEPLOYMENT` | Yes | `gpt-4` | Must match Azure deployment name |
| `AZURE_OPENAI_API_VERSION` | Yes | `2025-01-01-preview` | Check supported versions |
| `CORS_ALLOWED_ORIGINS` | No | `http://localhost:5173` | Comma-separated list. Defaults to common Vite/CRA dev URLs. |

**Never commit `.env` to Git. Add it to `.gitignore` if using version control.**

---

## API Endpoints

### Chat Interface
- `POST /api/intake/start` — Begin a new meeting intake
- `POST /api/intake/next` — Continue conversational intake flow
- `POST /api/wiki/query` — Query the wiki for client information

### Dashboard
- `GET /api/clients` — List all clients with recent summaries
- `GET /api/dashboard/metrics` — Retrieve key metrics

### Admin
- `POST /api/admin/reindex-wiki` — Rebuild wiki index
- `POST /api/admin/search-status` — Check qmd search index status
- `POST /api/admin/rebuild-wiki` — Rebuild `index.md` and `log.md`

For full API details, see `backend/app/routes/`.

---

## Features

✓ **Chat-based intake** — Conversational client meeting recording via LLM  
✓ **LLM summaries** — Automated, professional meeting summary generation  
✓ **Wiki storage** — Organized, searchable repository of client intelligence  
✓ **Fast wiki search** — In-process BM25 search; ~30 ms per query for ~150 docs  
✓ **Dashboard view** — Real-time metrics and activity feed  
✓ **Region classification** — Automatic geographic categorization  
✓ **Audit logging** — Detailed log of all ingests and queries  
✓ **Professional UI** — Modern, responsive interface for sales teams  

---

## Support & Documentation

- **Azure OpenAI Setup** — See `LLM_README.md`
- **Prompt Engineering** — See `PROMPT_ENGINEERING_IMPROVEMENTS.md`
- **Wiki Structure** — See `backend/data/wiki/schema.md`
- **API Details** — See source files in `backend/app/routes/`

---

## Next Steps

1. ✅ Complete the Quick Start section above
2. 🎯 Run `python scripts/seed_wiki.py` to populate sample data
3. 💬 Test the chat interface at http://localhost:5173
4. 📊 View metrics on the Dashboard tab
5. 🔍 Try searching clients in the Ask tab
6. 📖 Review `backend/data/wiki/index.md` to see all indexed clients

---

## License

Internal use only.
