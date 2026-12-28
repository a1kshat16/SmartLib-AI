# SmartLib AI — Phase 4G–4K update
Base input: source archive from Git commit 0169b7a (Phase 4E–4F).

## Installation (Windows PowerShell 5.1)
Extract this ZIP outside your repository, for example into Downloads\SmartLib_Phase4G-4K.
From the SmartLib project root:
```powershell
Set-Location "$env:USERPROFILE\smartlib-ai"
.\.venv\Scripts\Activate.ps1
$installer = "$env:USERPROFILE\Downloads\SmartLib_Phase4G-4K\apply_update.py"
python $installer --check
if ($LASTEXITCODE -ne 0) { throw "Preflight failed" }
python $installer
if ($LASTEXITCODE -ne 0) { throw "Installation failed" }
git status --short
```
The installer checks all original and new file hashes and refuses unexpected local changes. It accepts Git CRLF/LF differences. It does not alter your database, .env, migration, or package versions. All source code is in files/ and can be reviewed before applying.

## Testing
Start Docker Desktop, then:
```powershell
docker compose up -d --wait
python -m scripts.check_environment
python -m ruff check backend scripts
python -m pytest backend/tests/unit/test_library_operations.py backend/tests/integration/test_library_operations_api.py backend/tests/integration/test_library_concurrency.py -q --tb=short -x
python -m pytest -q --tb=short
python -m alembic check
python -m scripts.check_database
git diff --check
```
Expected source-level result: 105 operations, 47 application tables, 637 tests collected if no other changes. The new concurrency tests temporarily commit isolated test rows and delete only those rows in finally; an forcibly terminated run may leave IT-RACE-* fixture records. Run against the local development database, never against production.

## Modules / operation summary
- Reservations: POST/GET /reservations; GET /reservations/my; GET /reservations/{id}; POST /reservations/{id}/cancel; POST /reservations/refresh?book_id=...&library_id=....
- Fines: GET /fines and /fines/my, GET /fines/{id}; POST and GET /fines/{id}/payments; POST /fines/{id}/waive; POST /loans/{id}/lost and /loans/{id}/damage-fine.
- Transfers: POST/GET /book-transfers; GET /book-transfers/{id}; POST /book-transfers/{id}/approve, /dispatch, /receive, /cancel, /reject. Approve/dispatch/cancel/reject accept {} or notes; receive accepts optional destination shelf_id.
- Search: GET /search/books with q, library_id, category_id, language, year_from, year_to, available_only, page, page_size. Uses PostgreSQL lexical ranking + pg_trgm title similarity, exact ISBN, title/author substring.
- Existing book availability adds transfer_pending so requested/approved transfers are not shown as available.

All paths above have the existing /api/v1 prefix. All endpoints are authenticated and respect existing permissions and university scope.

## Reservation workflow
FIFO per book/library, deterministic ordering by created_at then id. Active reservations are unique per user/book. Available copies are assigned automatically when reserved, returned, received, made available, or created. Holds use the borrowing policy. Checkout only fulfills a ready hold assigned to that borrower; users with full borrowing capacity or blocked fines must still satisfy existing eligibility rules. Cancellation/expiry reassigns released copies. Renewal is blocked if another borrower has an active reservation at the loan's library. Ready notifications are persisted in notifications, not sent by email.

Expiration is lazy on relevant successful operations, explicit via /reservations/refresh, or periodic through the optional process:
```powershell
python -m scripts.expire_reservations --actor smartlib_admin
python -m scripts.expire_reservations --actor smartlib_admin --watch --interval 60
```
The latter runs until Ctrl+C; use a separate VS Code terminal. No scheduler installation is required. For an unattended deployment run it under a process supervisor.

## Fine processing
Amounts are INR, with Decimal arithmetic. POST payments body example:
```json
{"request_id":"3fa85f64-5717-4562-b3fc-2c963f66afa6","amount":"25.00","payment_method":"cash","transaction_reference":null,"notes":null}
```
Generate a new UUID for each new payment and reuse that UUID on retried requests. A replay returns the existing receipt and current fine balance, and cannot double-record the same payment. Staff record payments already received; this does not integrate a payment gateway or move money. Fine waivers require reasons, and all changes are audited. Lost and damaged assessments require an explicit authorized amount. Lost loans are terminal; recovery would require a separately designed workflow.

## Verification in assistant workspace
- Ruff checks passed; all 360 unit tests passed.
- 141 targeted integration/regression tests passed against an isolated PostgreSQL 16.2 test schema, plus 3 independent-session race tests passed.
- Fuzzy search integration test was not executed because isolated PostgreSQL lacks pg_trgm. Temporary database used a text domain in place of citext and pgvector 0.6.2 rather than the user's PostgreSQL 17 deployment. No migration check was possible against the user's local database. Run the entire suite on your Docker environment.
- Application OpenAPI contains 105 operations; no models or migrations changed.

## Commit after successful Windows verification
```powershell
git add backend/app backend/tests scripts/expire_reservations.py
git diff --cached --check
git commit -m "Phase 4G-4K - Reservations, fine settlement, transfers, search and concurrency testing"
git status --short
```
