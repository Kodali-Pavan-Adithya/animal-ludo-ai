# 🦁 Animal Ludo AI — Python & FastAPI

An interactive **Ludo Game with Explainable Heuristic AI** built with **Python**, **FastAPI**, and **HTML5 Canvas** — designed as a portfolio-ready AI Engineer project.

## Features
- **4 Animal Teams**: Red Lion (🦁), Green Frog (🐸), Yellow Tiger (🐯), Blue Shark (🦈)
- **3 AI Difficulty Levels**:
  - `easy` — Random exploratory agent
  - `medium` — Greedy capture & home-first heuristic
  - `hard` — Tactical risk-reward agent (evaluates captures, safe stars, home stretch entry, and opponent threat distance 1–6 steps behind)
- **Explainable AI (XAI) Panel**: Displays live move scores and reasoning for every AI turn
- **Game Modes**: 1 Human vs 3 AI, 2 Humans vs 2 AI, or 4-Bot AI vs AI Demo
- **Interactive Swagger API Docs**: Visit `/docs` when running the server

---

## Run Locally (2 Commands)
```bash
pip install -r requirements.txt
uvicorn main:app --reload
```
Open **http://127.0.0.1:8000** in your browser (API docs at **http://127.0.0.1:8000/docs**).

---

## Deploy for a Free Online Live Link (2 Minutes)

### Option 1: Render.com (Recommended — Free HTTPS URL)
1. Upload this folder to a new **GitHub** repository.
2. Go to [https://render.com](https://render.com) → **New +** → **Blueprint** (or **Web Service**).
3. Connect your GitHub repo (`render.yaml` is already included!).
4. Click **Deploy** — in ~1 minute you get a live URL like `https://animal-ludo-ai-fastapi.onrender.com`.

### Option 2: Hugging Face Spaces (Docker)
1. Create a new Space on [https://huggingface.co/spaces](https://huggingface.co/spaces) and choose **Docker** SDK.
2. Upload all files in this folder (`Dockerfile` is already configured for port `7860`).
3. Your live game URL will be ready automatically!
