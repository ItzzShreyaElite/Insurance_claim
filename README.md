# ClaimLedger — Insurance Claim Assistant

ClaimLedger is a local demonstration portal for understanding sample insurance claims. It combines a responsive browser UI, a FastAPI service, SQLite-backed claim records, policy clause retrieval, and an optional Gemini answer generator.

## Run locally

From the project root, activate your virtual environment and install dependencies if needed:

```powershell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn backend.mock_api:app --reload
```

Open <http://127.0.0.1:8000>. The first API startup creates `data/claimledger.db` and imports the bundled sample claims from `data/claims.json` when the database is empty. The JSON file remains the seed fixture; SQLite is used for subsequent reads.

## Deploy online

This repository includes a Render Blueprint in `render.yaml`. Push the project to GitHub, sign in to Render, choose **New → Blueprint**, and connect this repository. Render will build the FastAPI web service and provide an HTTPS URL. Add `GEMINI_API_KEY` in the Render service's Environment settings if you want model-generated replies. Online hosting uses the visitor's browser speech for audio; the Windows SAPI WAV button is only available when the server itself runs on Windows.

The demonstration sign-in is `demo` / `demo123`. This is a browser-only demo gate, not real authentication; it does not protect API routes. English and Kannada can be selected on the sign-in screen or in the portal header.

The portal also includes a persistent light/dark theme, a clear-chat action, a claim progress timeline, and a privacy information popover beside the session label. The popover explains which sample identifiers the public API omits and how chat context is sent to the assistant. Do not use real personal data in this demo.

## Optional Gemini responses

Copy `.env.example` to `.env` and replace `PASTE_YOUR_GEMINI_API_KEY_HERE` with your Gemini API key to enable AI-generated conversational answers. `GEMINI_MODEL` can optionally select a compatible Gemini model; the default is `gemini-2.5-flash`. Keep `.env` private; it is excluded from Git. Without a key, the assistant uses a local response builder for greetings and common claim, amount, status, deduction, next-step, and policy questions. Restart the server after changing `.env`.

## Assistant voice

The microphone button uses the browser's Web Speech recognition implementation. The speaker control shows On/Off, saves the preference in the browser, and enables automatic speech synthesis for subsequent assistant answers. Each assistant reply also has a **Play reply aloud** control that generates a WAV with the installed Windows voice, so the reply can be played directly if browser speech is unavailable. The Windows audio control requires Windows PowerShell and an installed SAPI voice; the browser speaker supports the selected English or Kannada interface when a matching browser voice is available.

## API

- `GET /api/health` — service health
- `GET /api/claims` — sample claim records for the UI
- `GET /api/claims/{claim_id}` — one sample claim
- `POST /api/ask` — claim and policy grounded explanation

The bundled records are sample data and the site is not a live insurer portal. The demo does not implement identity verification, real user accounts, uploads, or insurer adjudication. Add production authentication, authorization, audit logging, secret management, and a policy-approved data store before using real customer information.
