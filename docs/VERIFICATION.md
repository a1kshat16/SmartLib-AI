# Verification

- Backend unit tests: **371 passed** in the build environment, including 11 added tests covering the learning/SMTP additions. Existing 360 unit tests also passed before the extension.
- React production build: TypeScript compilation and Vite build passed. The compiled output is included.
- Frontend browser smoke test on Chromium with explicitly mocked JSON responses: passed landing page, administrator login/overview, student login/catalogue, single-page image upload, summary and Q&A display, page-1 scoped follow-up chat, and mobile width/overflow check. This is a frontend workflow test, not live backend or real AI validation.
- FastAPI application imports and generates OpenAPI (128 operations); SPA HTML, assets, deep linking and JSON root were smoke-checked without a running database.
- Live PostgreSQL/Redis integration tests (including two additional learning integration tests) were not run: a Docker/database service was unavailable in the packaging environment. Run the integration suite against the seeded local demo database.
- No live Ollama/Gemini inference, actual email relay or physical camera was available for an end-to-end test. Configure and verify these locally. The OCR/PDF/image-processing paths and mocked responses are covered by unit tests; actual OCR executable and model availability are external.
- PowerShell scripts are included for the intended Windows environment; they were not executed in this Linux packaging environment. Container availability and dependency downloads are required.

## Manual acceptance checklist
1. Run setup.ps1, confirm database and Redis readiness, then start.ps1.
2. Sign in as the seeded administrator and student in separate browser contexts; confirm role restrictions and server-side 403 responses to unauthorized protected API calls.
3. Create a catalogue title/copy, reserve as student, issue/return/renew through admin, confirm status changes and notifications.
4. Open Mailpit, test verification link and password reset. Optionally enable SMTP_LOGIN_OTP after both email addresses are verified. Test an invalid/expired code and correct code.
5. Start local Ollama; upload a readable PDF and ask a question from a particular page. Check citations and that another user cannot open a private document.
6. Allow camera access and photograph one page, or upload a single-page image. Confirm the single-page checkbox, review summary, Q&A and extracted text. Ask follow-up and verify page 1 is the scope.
7. With only a text model, install Tesseract and check OCR quality. If using a vision model, test a photo containing two pages and confirm the system rejects it when detected. Review model limitations.
8. Connect real SMTP only when ready, test one verified address, and inspect the delivery status. Do not use demo addresses for outbound email.

## Mobile update verification
- Latest backend suite: **379 unit tests passed** (8 new launcher argument checks), including rejection of wildcard/public addresses and requiring explicit HTTP demo mode or a certificate/key pair on LAN.
- Latest React/Vite production build passed.
- Chromium smoke tests passed at 360 px (simulated HTTPS origin) and 390 px (simulated private IP HTTP origin), covering admin and student dashboard layout/navigation, original learning/scanning workflow, mobile camera-picker input with rear-camera capture attribute, submitted photo preparation, mocked summaries, Q&A and page-scoped chat, and absence of live-preview button on insecure HTTP. Browser automation supplies image files and mocked API responses; it does not launch a real handset's native camera or perform live AI inference.
- Windows PowerShell mobile startup, firewall behavior, actual phone-to-laptop network connectivity, trusted TLS certificates, and physical Android/iPhone camera hardware require local testing. Do not use mobile demo HTTP for real credentials or private data.

## Unified account update
- 396 backend unit tests passed, including 17 new registration/OTP/single-admin
  checks. Tests exercised verified-only student creation, rejection of injected
  role/affiliation parameters, hashed pending credentials, SMTP failure cleanup,
  one-time registration links, one-time login codes, verification before token
  issuance, and rejection of new privileged roles with faked services.
- The React TypeScript/Vite production build passed. Mocked Chromium tests passed
  on a simulated private-network origin at desktop and 390-pixel mobile width,
  demonstrating self-registration, registration-link confirmation, common login,
  OTP input, role routing, catalogue, scan/Q&A and page-specific chat. These
  tests do not send actual messages or authenticate against a real database.
- FastAPI serves all new and legacy account SPA routes; schema contains 130 API
  operations. Existing 47 database tables and migrations are unchanged.
- A full real PostgreSQL/Redis/SMTP integration test, actual email OTP delivery,
  and Windows installation with this new version must be verified locally.
  The preceding version's real password reset and mobile scanner were confirmed
  from user-provided logs, not a live test of this upgrade.
- Single-admin policy is enforced by the user-management API and the supported
  launcher validates the existing account data. If a previous database contains
  other staff roles, the launcher refuses to start rather than modifying them.

## Administrator member-removal update

- 410 backend unit tests passed, including 14 new tests that cover removal policy, protected roles, blocked
  obligations, auditing, token revocation, and the DELETE HTTP response.
- React TypeScript/Vite build passed; OpenAPI now exposes 131 operations.
- The new UI smoke-test scenarios are included but could not run in this
  execution environment because its Chromium executable was missing.
- Live PostgreSQL integration tests are included for local verification;
  they were not run here. No database migration is required.

## Advanced study update
- 438 backend unit tests passed (28 additional study and recommendation tests).
- React/TypeScript/Vite production build passed. OpenAPI contains 133 operations;
  no database schema, model configuration or requirements change is necessary.
- Controlled model fixtures test general and page-specific quizzes, Hindi prompt
  selection, source bounds, invalid model structures, document access failures,
  cloud consent, catalogue scoping, deduplication, AI ranking and fallback.
- Updated desktop/mobile browser smoke scenarios are included, but the local
  Chromium binary was unavailable in this execution environment. Actual
  Ollama/Gemini quality, OCR on real photos, PostgreSQL integration, and phone
  behavior must be checked on the installed computer.
- Quiz scores and flashcard position are session UI state; exported study
  material can be saved as text. They are not stored as database grades.

### Librarian portal update

The previous staff-account restriction is superseded: the launcher still refuses additional administrator roles, while multiple university-scoped librarians are permitted. Added tests for designation, cross-university scope, permission allowlist, role filtering, conversion, and removal. Browser smoke tests and transactional PostgreSQL integration tests are supplied for local execution.
