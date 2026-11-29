# 🚀 Nexora HRMS & Knowledge Platform: Complete Deployment Guide

This guide details three industry-standard ways to deploy the **Nexora HRMS & Dual-Brain Knowledge Platform**:
1. **Option 1: 100% Free Cloud Deployment (Supabase / Render / Vercel)** — *Best for portfolio links & college interviews (Public HTTPS URL).*
2. **Option 2: 1-Command Production Docker Compose (VPS / AWS / DigitalOcean / Local)** — *Best for self-hosted instances & full control.*
3. **Option 3: Instant 60-Second Public Tunnel (Cloudflare Tunnel / ngrok)** — *Best for sharing right now from your laptop.*

---

## 🌟 Option 1: 100% Free Cloud Deployment (Recommended for Interviews)

### Step 1: Free Cloud PostgreSQL with `pgvector` (Supabase or Neon)
1. Go to [supabase.com](https://supabase.com) and create a free project.
2. In Supabase Dashboard $\rightarrow$ **Database** $\rightarrow$ **Extensions**, search for `vector` and enable it (toggle ON).
3. In **Settings** $\rightarrow$ **Database**, copy your **URI connection string**:
   ```
   postgresql://postgres:[YOUR-PASSWORD]@db.[YOUR-PROJECT-REF].supabase.co:5432/postgres
   ```
   *(Make sure to change `postgresql://` to `postgresql+psycopg2://` for SQLAlchemy).*

---

### Step 2: Deploy Backend to Render (Free Tier)
1. Push your repository to GitHub:
   ```bash
   git add .
   git commit -m "Add production deployment configs"
   git push origin main
   ```
2. Go to [render.com](https://render.com) and sign in with GitHub.
3. Click **New +** $\rightarrow$ **Web Service** $\rightarrow$ Connect your repository.
4. Fill in the settings:
   * **Root Directory**: `backend`
   * **Runtime**: `Python 3`
   * **Build Command**:
     ```bash
     pip install -r requirements.txt && python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"
     ```
   * **Start Command**:
     ```bash
     python -m app.start
     ```
5. In **Environment Variables**, add:
   * `DATABASE_URL`: Your Supabase connection string (`postgresql+psycopg2://...`)
   * `JWT_SECRET`: Any random 32-character string (e.g. `n3x0ra-sup3r-s3cur3-k3y-2026`)
   * `LLM_PROVIDER`: `ollama` *(app gracefully synthesizes answers via Hybrid Search if Ollama is offline, or you can set `LLM_PROVIDER=openai` / `anthropic` if you have an API key)*
6. Click **Deploy Web Service**. Render will build the service and output your live backend URL (e.g., `https://nexora-backend.onrender.com`).

---

### Step 3: Deploy Frontend to Vercel (Free Global CDN)
1. Go to [vercel.com](https://vercel.com) and click **Add New...** $\rightarrow$ **Project**.
2. Import your GitHub repository.
3. Configure the project:
   * **Root Directory**: Click edit and select `frontend`.
   * **Framework Preset**: `Vite`
4. In `frontend/vite.config.ts`, ensure requests point to your new Render backend or configure Vercel proxy.
5. Click **Deploy**. In under 60 seconds, you will receive a live URL:
   `https://nexora-hrms.vercel.app`

---

## 🐳 Option 2: 1-Command Production Docker Compose

If you have a Linux VPS (DigitalOcean Droplet, AWS EC2, Hetzner, or local Docker Desktop):

1. Clone your repo onto the server:
   ```bash
   git clone <your-repo-url>
   cd ai-employee-agent
   ```

2. Run the entire multi-container stack in the background:
   ```bash
   docker compose up --build -d
   ```

3. What happens automatically:
   * **PostgreSQL 16 Container (`nexora-postgres`)**: Boots with native `pgvector` enabled and healthy.
   * **Backend Container (`nexora-backend`)**: Waits for DB, runs table creations, seeds all demo employees, leave balances, attendance logs, and payroll, then starts Uvicorn on port `8000`.
   * **Frontend Container (`nexora-frontend`)**: Builds React SPA with Vite, puts it behind Nginx, configures reverse proxy for `/api/`, and listens on port `3000` (or `80`).

4. Open your browser:
   * Frontend: `http://<YOUR-SERVER-IP>:3000`
   * Swagger Docs: `http://<YOUR-SERVER-IP>:8000/docs`

5. Stop or restart anytime:
   ```bash
   docker compose down        # Stop services
   docker compose logs -f     # View live logs
   ```

---

## ⚡ Option 3: Instant 60-Second Public Tunnel (Demo Right Now)

If you want a public HTTPS link **right now** from your running localhost without setting up any cloud accounts:

### Method: Cloudflare Quick Tunnel (Free, no account needed)
1. Download `cloudflared.exe` from [Cloudflare Releases](https://github.com/cloudflare/cloudflared/releases).
2. Run in a terminal:
   ```powershell
   cloudflared tunnel --url http://localhost:5173
   ```
3. Cloudflare will output an instant, secure public URL:
   `https://random-words.trycloudflare.com`
4. Anyone in the world can open that link on their phone or browser to interact with your live system!

---

## 🔑 Production Demo Credentials

All seeded accounts use password: **`Nexora@Demo123`**

| Role | Email | Use Case to Showcase |
| :--- | :--- | :--- |
| **Full Stack Engineer** | `employee@nexora.local` | Apply for leaves, live clock-in timer, payslip view, hardware list |
| **Engineering Manager** | `manager@nexora.local` | Approve/reject employee leave requests, review team attendance |
| **Head of People Ops** | `hr@nexora.local` | Manage company-wide records, payroll structures, documents |
| **VP of Platform (Admin)**| `admin@nexora.local` | Live telemetry dashboard, Knowledge Health diagnostics, audit logs |
