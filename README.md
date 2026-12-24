# WhatsApp IQ

WhatsApp IQ scores forwarded WhatsApp messages for misinformation risk in English and Hinglish, then cross-checks claims against Indian and global fact-checking sources. It runs locally on Windows with a FastAPI backend, a React web dashboard, and an always-on-top PySide6 desktop overlay.

## How it works

Every message or file passes through three layers:

1. Input ingestion (`backend/app/ingestion/`) normalizes plain text, URLs, screenshots and images, voice notes and audio, short videos, PDFs, and exported WhatsApp chats (`.txt`, `.zip`, `.json`, `.csv`). Screenshots run RapidOCR locally alongside Gemini Vision for dark-mode chats and posters. Audio and video use `ffmpeg` and `faster-whisper`, with keyframe OCR for video.
2. Local scoring combines 28 hand-crafted Indian WhatsApp feature engineering signals (ALL-CAPS ratio, urgency and share-now cues, emotional triggers, Unicode spoofing, forward markers, and suspicious URLs) with character and word TF-IDF inside LightGBM and TreeSHAP (`backend/app/fe/`), alongside a fine-tuned `l3cube-pune/hing-mbert` transformer (`backend/app/nlp/muril_classifier.py`). A fusion layer calibrates both scores and guards benign greetings and everyday chats against false alarms.
3. Live verification (`backend/app/factcheck/` and `backend/app/nlp/gemini_forensics.py`) queries Indian IFCN RSS feeds (Vishvas News, Fact Crescendo, Alt News, Factly), Google News India and Global RSS, Wikipedia, an optional Google Fact Check API key, and a local offline FAISS archive of 112 debunked Indian claims. Gemini (`gemini-4-hydrogen` with automatic failover to `gemini-3.5-flash-lite` and `gemini-3.1-flash-lite`) synthesizes the retrieved evidence, translates Hinglish forwards, flags manipulation tactics, and drafts polite English and Hinglish replies for family groups.

## Desktop overlay and web dashboard

The web interface runs at `http://127.0.0.1:8000` (with interactive OpenAPI docs at `/docs`) and lets you paste messages, drop files, audit exported group chats with anonymized sender labels, and review recent checks.

The PySide6 desktop overlay (`desktop_dock/whatsapp_iq_dock.py`) floats as a compact bar (`Snap | Paste | WhatsApp IQ`) above WhatsApp Web or WhatsApp Desktop. It stays idle until you click it, press a shortcut (`Ctrl+Shift+S` to snip a region, `Ctrl+Shift+V` to check clipboard contents, `Ctrl+Shift+Space` to toggle the drawer), or take a Windows screenshot with `Win+Shift+S`. Results sync directly to the web dashboard.

## Setup and running locally

You need Python 3.10 to 3.12 and Node.js 18+ (Node.js is only needed when building the frontend from source).

1. Copy `backend/.env.example` to `backend/.env` and add your `GEMINI_API_KEY`.
2. Create the Python environment and install backend dependencies:
   ```powershell
   .\setup_portable.ps1
   ```
3. Build the React frontend:
   ```powershell
   Set-Location frontend
   npm install
   npm run build
   Set-Location ..
   ```
4. Train or rebuild the fine-tuned HingMBERT weights and offline FAISS index (excluded from Git due to file size; LightGBM and TF-IDF artifacts are included in `backend/artifacts/`):
   ```powershell
   backend\.venv\Scripts\python.exe backend\scripts\train_local_pipeline.py
   ```
5. Start the backend and desktop overlay:
   ```powershell
   .\RUN_WHATSAPP_IQ.bat
   ```

Useful launcher flags:
- `.\start_app.ps1 -NoDock` starts only the web server without the desktop overlay.
- `.\start_app.ps1 -Dev` runs FastAPI with auto-reload on port 8000 and Vite on port 5173.
- `.\launch_dock.ps1` launches only the desktop overlay.
- `.\package_portable.ps1 -Zip` creates a portable bundle for another Windows machine (it includes trained weights and `frontend/dist`, so the target machine needs only Python 3.10 to 3.12).

## Repository layout

- `backend/app/` holds the FastAPI app, ingestion adapters, 28-signal feature engineering pipeline, HingMBERT classifier, fusion engine, Gemini forensics, and live fact-checkers.
- `backend/data/` contains the curated Indian WhatsApp stress-test and training seed dataset.
- `backend/scripts/train_local_pipeline.py` trains the LightGBM, TF-IDF, HingMBERT, fusion, and FAISS artifacts locally.
- `backend/tests/` contains pytest suites for the pipeline, Gemini timeout failover, and PySide6 desktop overlay.
- `desktop_dock/whatsapp_iq_dock.py` is the always-on-top Windows overlay and region snipper.
- `frontend/` is the React, TypeScript, and Tailwind CSS dashboard.
- `notebooks/` has the Google Colab Pro notebooks used for dataset exploration and model training.

## Evaluation

Evaluated on the held-out test split and a 60-item Gold WhatsApp stress-test covering calm medical hoaxes, Hinglish scams, and benign festival greetings:

| Model | Test F1 | Test AUC | Gold 60 F1 | Gold 60 AUC |
| :--- | :---: | :---: | :---: | :---: |
| 28 FE signals + LightGBM | 0.716 | 0.794 | 0.866 | 0.912 |
| Char/Word TF-IDF + LogReg | 0.928 | 0.986 | 0.959 | 0.984 |
| 28 FE + OOF TF-IDF + LightGBM | 0.937 | 0.984 | 0.944 | 0.966 |
| Fine-tuned HingMBERT (`l3cube-pune/hing-mbert`) | 0.969 | 0.995 | 0.946 | 0.995 |
| Hybrid fusion meta-learner | 0.973 | 0.995 | 0.946 | 0.995 |

Benign Good Morning and greeting false-positive rate is 0.0% (12/12 safe, average risk 4.0 / 100).

## Deploying online

The repository includes a two-stage `Dockerfile`, a headless `backend/requirements-server.txt`, and static SPA configs for Vercel (`frontend/vercel.json`) and Cloudflare Pages (`frontend/public/_redirects`).

1. Deploy the backend container from this repository on a Docker host with enough memory for PyTorch and RapidOCR (for example, a free 16 GB RAM Docker Space on Hugging Face Spaces, Railway, or Fly.io). Set `GEMINI_API_KEY` as a secret environment variable. Optionally set `MURIL_MODEL_REPO` to a Hugging Face model repo holding your fine-tuned HingMBERT checkpoint, and set `CORS_ORIGINS` to your frontend URL.
2. Deploy the frontend from the `frontend` directory on Vercel or Cloudflare Pages with build command `npm run build`, output directory `dist`, and environment variable `VITE_API_BASE_URL` pointing to your deployed backend URL (with no trailing slash).
3. To run the floating Windows Sidekick on any Windows PC without installing Python or API keys, build a standalone executable pointed at your deployed URLs and upload `dist_sidekick/WhatsApp_IQ_Sidekick.exe` to a GitHub Release:
   ```powershell
   .\desktop_dock\build_sidekick_exe.ps1 -ApiUrl "https://your-space.hf.space" -DashboardUrl "https://whatsapp-iq.vercel.app"
   ```
   Users can also change the server URL anytime from the system tray menu ("Configure Server URL...").

## Running tests

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest tests\ -v
```
