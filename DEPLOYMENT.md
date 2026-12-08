# Cloud Deployment Guide (Neon + Render + Vercel)

This stack splits cleanly across permanent/free cloud tiers:
- **Database:** [Neon](https://neon.tech/) Serverless PostgreSQL (no 30-day expiry; supports PL/pgSQL views, functions, and triggers)
- **Backend API:** [Render](https://render.com/) Web Service (`backend/` via [render.yaml](render.yaml), including in-memory DuckDB OLAP)
- **Frontend UI:** [Vercel](https://vercel.com/) Static Hobby Hosting (`frontend/` via [frontend/vercel.json](frontend/vercel.json))

---

## 1. Create the Database on Neon

1. Create a new Neon project and copy its **Connection String** (e.g. `postgresql://user:pass@ep-xxx.aws.neon.tech/neondb?sslmode=require`).
2. Either migrate your existing local `trade_db` (which already contains your 217 countries, UN Comtrade flows, and WITS tariffs):
   ```powershell
   pg_dump -U postgres -d trade_db --no-owner --no-privileges -f trade_db_dump.sql
   psql "YOUR_NEON_CONNECTION_STRING" -f trade_db_dump.sql
   ```
   Or initialize a fresh database from scratch:
   ```powershell
   psql "YOUR_NEON_CONNECTION_STRING" -f database/schema.sql
   psql "YOUR_NEON_CONNECTION_STRING" -f database/views.sql
   psql "YOUR_NEON_CONNECTION_STRING" -f database/functions.sql
   psql "YOUR_NEON_CONNECTION_STRING" -f database/triggers.sql
   psql "YOUR_NEON_CONNECTION_STRING" -f database/comprehensive_trade_data.sql

   # Optional: sync 217 countries + live trade/tariffs directly into Neon
   & "backend\.venv\Scripts\python.exe" etl/ingest_real_data.py --database-url "YOUR_NEON_CONNECTION_STRING" --sync-countries --comtrade --years 2023 2024
   ```

---

## 2. Deploy the FastAPI Backend on Render

1. Push this repo to GitHub.
   *(Tip: `frontend/node_modules/` and `.env` were tracked in earlier commits — ensure your `.env` secrets are never pushed publicly, and set `DATABASE_URL` in Render's Environment tab.)*
2. On Render, click **New + -> Blueprint** (auto-reads [render.yaml](render.yaml)) or **New + -> Web Service**:
   - **Root Directory:** `backend`
   - **Runtime:** Python 3 (`PYTHON_VERSION=3.12.7`)
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/health`
3. Set Environment Variables on Render:
   - `DATABASE_URL`: your Neon connection string (`?sslmode=require`)
   - `ALLOWED_ORIGINS`: your Vercel production URL (e.g. `https://your-app.vercel.app`)
   - `ALLOWED_ORIGIN_REGEX`: `https://.*\.vercel\.app`
   - `DEBUG`: `false`
4. Wait for deploy and verify `https://<your-render-service>.onrender.com/health` returns `{"status":"ok"}`.

---

## 3. Deploy the React Frontend on Vercel

1. On Vercel, click **Add New -> Project** and import the same GitHub repository.
2. Configure Project Settings:
   - **Root Directory:** `frontend` *(important — picks up [frontend/vercel.json](frontend/vercel.json) for SPA route rewrites)*
   - **Framework Preset:** Vite
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Add Environment Variable:
   - `VITE_API_URL`: `https://<your-render-service>.onrender.com` *(no `/api` suffix needed; [client.ts](frontend/src/api/client.ts) handles both)*
4. Deploy!

> **Free-Tier Cold Start Note:** Render's free web service spins down after 15 minutes of idle time, so the first API request after idle takes ~30–60 seconds while the backend wakes up.
