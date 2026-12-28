# SmartLib AI — Complete college library & AI study workspace

A full-stack university library project with a unified sign-in and email-confirmed student registration: React + TypeScript frontend, FastAPI backend, PostgreSQL 17/pgvector, Redis, SMTP notifications, and local-first AI. Includes a compiled frontend, source code, migrations, sample data, tests, Postman collection and API documentation.

## Updating your existing running project

If you already installed the member-removal update, use the non-destructive
[advanced study update](docs/ADVANCED_STUDY.md). For older account/OTP installs,
use the [member-removal updater](docs/MEMBER_REMOVAL.md); for the original
mobile-enabled release, use the [account updater](docs/ACCOUNT_UPGRADE.md).
Do not reinstall or overwrite your working project folder. Existing passwords,
database and AI settings are preserved.

## 1. Start on Windows (VS Code + PowerShell)

Prerequisites: Python 3.12 (Windows Python launcher `py`), Docker Desktop running with Linux containers, and an internet connection to install dependencies and download Docker images. Node.js 22/npm is only required to rebuild the frontend. Optional AI prerequisites are below.

1. Extract this ZIP into a new folder. Open the **smartlib-fullstack** folder in VS Code, not your previous backend folder.
2. Open a PowerShell terminal in that folder. Stop any other API running on port 8000. Ensure ports 5436, 6381, 1025 and 8025 are free.
3. Run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\setup.ps1
.\start.ps1
```

The setup generates a private .env, installs dependencies, starts PostgreSQL/Redis/Mailpit, applies Alembic migrations, and seeds the demo university. When prompted, choose and confirm a password of 12–128 characters for **smartlib_admin** and **demo_student**. These are not preset passwords. Re-running setup preserves existing accounts and secrets.

| Page | Address |
|---|---|
| Landing | http://127.0.0.1:8000 |
| Shared sign-in | http://127.0.0.1:8000/login |
| Student sign-up | http://127.0.0.1:8000/register |
| API documentation | http://127.0.0.1:8000/docs |
| Local SMTP inbox (Mailpit) | http://127.0.0.1:8025 |

Stop the app with Ctrl+C. Use `docker compose stop` to stop infrastructure without deleting data. Do not run `docker compose down -v` unless you intentionally want to delete the database.

### Use SmartLib on Android or iPhone

The app runs in your mobile browser; the Windows laptop still hosts the database, API, AI and background jobs. Both devices must be on the same trusted private Wi-Fi. Stop the localhost server (Ctrl+C) before starting mobile mode.

```powershell
.\start.ps1 -Mobile
```

Select the Wi-Fi IPv4 address if asked. On your phone open the address printed by the script, for example `http://192.168.1.25:8000` (replace this example with your actual laptop IPv4). The same address also works in your laptop browser. Open /login for either account or /register to create a student. If automatic detection picks a wrong interface, run `ipconfig` and start explicitly, e.g. `.\start.ps1 -Mobile -LanIP 192.168.1.25`.

**Important:** HTTP mobile mode is for synthetic demo data only, on your own trusted network. Passwords and other traffic are not encrypted. Use a trusted HTTPS certificate for real institutional credentials, private documents, and live in-browser camera preview:

```powershell
.\start.ps1 -Mobile -LanIP 192.168.1.25 -HttpsCert C:\certs\smartlib.pem -HttpsKey C:\certs\smartlib-key.pem
```

The certificate must match the selected IP address and be trusted by the phone; obtain it through your institution or a properly configured local CA and verify trust normally. Use the printed HTTPS URL. Do not bypass certificate warnings. Never expose the development server to the internet. Mobile HTTP mode constrains SMTP to local Mailpit and disables cloud processing. The email links use the active mobile URL, and Mailpit's inbox is available only on the laptop.

On a phone, open AI Study Studio → Scan a page → **Take photo** (native rear-camera capture on supporting browsers), or **Upload photo**. The browser prepares a JPEG up to 2600 pixels on the longest side, and the server validates it. Confirm it contains only one page. A live camera preview is additionally available on secure origins. If a browser does not decode a HEIC photo, take or export it as JPEG. On iOS, the browser may choose whether to show its camera or photo picker. The AI server still needs its OCR/model configured.

If the phone cannot connect, check that both devices use the same non-guest Wi-Fi, the laptop's server is running, and the IPv4 matches. If Windows Defender Firewall blocks connections, allow Python on the **private network only**, preferably scoped to the local subnet and TCP port 8000. Do not disable the firewall and do not forward the router port. Some networks isolate clients, requiring another trusted network.

See [Mobile testing](docs/MOBILE.md) for the complete checklist. This is a responsive browser app, not an Android APK, iOS native app, or offline client.

## 2. What to demonstrate

**Student/faculty portal:** protected login, catalogue search and filtering, copies and availability, reservations, borrowing history, fines, notifications, personal account, AI study studio, private PDF uploads, camera capture or image upload, single-page summary, key points, generated Q&A, extracted text and page-specific follow-up questions. Download study notes or source documents where permitted. Generate multiple-choice quizzes with instant scoring, interactive flashcards, revision summaries, and interest-based AI book recommendations from actual catalogue matches.

**Administrator portal:** shared sign-in with role-directed protected admin dashboard, operational overview, books and metadata, physical inventory, users/roles, circulation (issue/return/renew), reservations, fines, institutional administration, lending policies, transfers, delivery history/retry, account and email verification. Only granted roles/permissions may perform API operations. A separate frontend route is not the security boundary: server-side RBAC and university/library scope checks are enforced.

## 3. Enable AI (local-first)

Install Ollama for your operating system and ensure it is running. In a second terminal:

```powershell
ollama pull qwen2.5:3b
```

Default .env configuration:

```dotenv
AI_PROVIDER=ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_TEXT_MODEL=qwen2.5:3b
ALLOW_CLOUD_PROCESSING=false
```

For scanned textbook pages, install Tesseract OCR and its English language data. If not on PATH, set e.g. `TESSERACT_CMD=C:/Program Files/Tesseract-OCR/tesseract.exe` in .env, using the actual installation path. Alternatively, install an Ollama vision-capable model supported on your hardware, for example:

```powershell
ollama pull llava:7b
```

Set `OLLAMA_VISION_MODEL=llava:7b` in .env. Restart SmartLib after editing .env. If no vision model is configured, page scanning relies on OCR; the user must confirm that the photo shows exactly one page. A vision model also checks that exactly one page is visible, but the check is not infallible. For best results, photograph a single flat, legible page in good light. Camera permission is required; localhost works, but remote deployment requires HTTPS. Uploading a photo is an alternative.

The AI studio supports text PDF ingestion and retrieval from the selected document (including page citations). Optional local vector retrieval:

```powershell
ollama pull all-minilm
```

Set `AI_EMBED_MODEL=all-minilm` (384-dimensional embeddings). New ingestions then attempt vector embeddings alongside lexical retrieval. Existing text-only documents can be re-uploaded for embeddings; lexical retrieval remains available. OCR and models are external installations and are not bundled. Scanned PDFs use bounded OCR for up to the configured number of scanned pages; split longer scanned PDFs before uploading.

**Optional Gemini:** use a model available to your account, set `AI_PROVIDER=gemini`, `GEMINI_MODEL=<your supported model name>`, `GEMINI_API_KEY=<your key>` and `ALLOW_CLOUD_PROCESSING=true`. Explicit cloud-processing consent is required; do not upload private material without authorization. Cloud provider quotas and costs may apply. Never commit .env.

## 4. SMTP email

Mailpit captures demo mail locally without sending it to real people. Open http://127.0.0.1:8025. Verify email links, password reset links, optional six-digit login OTP, transactional notices and overdue reminders in this inbox. The start script runs a background notification worker and reservation-expiry job.

To connect a real SMTP account, replace the Mailpit values in .env with your provider settings. Example Gmail configuration (requires an account eligible for app passwords):

```dotenv
SMTP_ENABLED=true
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_FROM=SmartLib AI <your-email@gmail.com>
SMTP_ALLOW_DEMO_RECIPIENTS=false
PUBLIC_APP_URL=http://127.0.0.1:8000
SMTP_LOGIN_OTP=true
```

Use actual credentials privately, and select a From address permitted by the SMTP provider. Change demo user email addresses locally with:

```powershell
.\.venv\Scripts\python.exe -m scripts.set_account_email demo_student your-institution-email@example.org
```

Sign in, use the Account page's verification action and confirm the link. OTP is enabled by default. Existing verified demo accounts receive codes in Mailpit; unverified accounts receive a verification link before signing in. The single administrator account is protected against creating or promoting another staff administrator. Real users need real verified addresses. For deployment use HTTPS and the actual public app URL. Never expose Mailpit or SMTP passwords publicly. Delivery logs record status; failure retries are limited.

## 5. Development & testing

Rebuild the UI after source changes:

```powershell
cd frontend
npm ci
npm run build
cd ..
.\start.ps1
```

Use `npm run dev` in frontend for a Vite development server; proxy targets the running backend. The production build is included and served by FastAPI on the same origin.

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/unit -q
.\.venv\Scripts\python.exe -m pytest backend/tests/integration -q
.\.venv\Scripts\python.exe -m scripts.check_database
.\.venv\Scripts\python.exe -m scripts.check_environment
```

Integration tests need reachable PostgreSQL/Redis. Use this dedicated demo database, not real student data. Integration fixtures operate against the configured database, often wrapping changes in transactions and rolling them back; do not assume all tests are non-destructive. Import `postman/SmartLib_OpenAPI.json` or the existing backend collection into Postman, use localhost port 8000 and your seeded credentials. The legacy collection expects password-only login; adapt it to submit the OTP or use the complete OpenAPI import. Do not disable OTP for ordinary use.

## 6. Layout

```text
smartlib-fullstack/
  backend/app/             API, models, security, RAG, OCR, SMTP services
  backend/migrations/         database migrations
  backend/tests/           unit and integration tests
  frontend/src/            React portals and AI studio
  frontend/dist/           prebuilt browser app
  frontend/tests/          browser smoke test (mock API)
  scripts/                 setup helpers, demo seed, background jobs
  docs/                    architecture, API, verification report
  postman/                 prior collection + complete OpenAPI import
  compose.yaml             PostgreSQL, Redis and Mailpit
  setup.ps1 / start.ps1    Windows commands
  .env.example             configuration template
```

## 7. Scope and verification

This is a local-development/internship project, not a certified production service. It does not include an actual online payment gateway, offline PWA caching, institutional SSO, bundled models, or live cloud deployment. Fine payments are staff-recorded transactions. AI may produce inaccuracies; check answers against the source page. Read docs/VERIFICATION.md for exactly what was tested. Keep uploaded documents private, and implement institutional retention policies, monitoring, backups and HTTPS before serving real users.

### Administrator reports (Phase 7)

Use Administration → Reports & analytics for date-filtered circulation,
student activity, book demand, current inventory and fine reports.
Download XLSX or PDF. Circulation supports accession, barcode and scanned QR
text. See [Admin analytics guide](docs/ADMIN_ANALYTICS.md).

Existing configured Phase 6 installations: extract this complete archive
into a separate folder and run `apply_analytics_update.py --project PATH --check`
then run without `--check` to install. Stop SmartLib before applying the update.

### Librarian workspace

Sign in as the single administrator and open **Librarians → Create** to appoint a university-scoped librarian. Each new librarian verifies their email and receives OTP at sign-in using the common login. The dedicated /librarian workspace supports circulation, inventory, catalogue, reports and the AI assistant, without administrator account management or system settings. See [Librarian portal](docs/LIBRARIAN_PORTAL.md).

Existing Phase 7 installations: stop SmartLib, extract this archive separately, and run `apply_librarian_update.py --project PATH --check` then without `--check`. Existing data and .env are unchanged.
