# Advanced AI Study Studio update

This update integrates the new learning tools directly into the existing SmartLib AI student and administrator workspaces. Existing authentication, email/OTP, member removal, book circulation, page scanning and PDF Q&A are retained. No new Python/npm dependencies, Ollama model or migration is required.

## Upgrade your installed project

Download the **complete** updated SmartLib full-stack ZIP. Extract it to a new Downloads folder, not the existing Desktop installation. Stop the running application with Ctrl+C. Keep Docker Desktop running.

Using PowerShell in the active installed project:

```powershell
cd "$env:USERPROFILE\OneDrive\Desktop\smartlib-fullstack"
$Update = "$env:USERPROFILE\Downloads\SmartLib_Advanced_Study\smartlib-fullstack"
py -3.12 "$Update\apply_study_update.py" --project "." --check
py -3.12 "$Update\apply_study_update.py" --project "."
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
python -m pytest backend/tests/unit -q
.\start.ps1
```

The example assumes you extracted the complete ZIP to Downloads/SmartLib_Advanced_Study. Run the apply command only if the check passes. The installer verifies baseline and replacement hashes, creates a local backup of replaced files, and refuses conflicting source files. It does not edit .env, .venv, Docker volumes, stored documents, existing users, or databases. If you use demo mobile HTTP mode instead, stop the server and use .\start.ps1 -Mobile. As before, use only test data on trusted Wi-Fi with Mailpit in mobile HTTP demo mode.

## New tools

Open **AI Study Studio → Practice & revision**.

- MCQ quiz: choose a general topic, saved PDF or scanned page. Choose the level, item count and language. Answer the questions and select Check answers to see the score, verified model answer index and explanations. Retake or export as text.
- Flashcards: reveal each answer, navigate to previous/next card and export the deck.
- Revision notes: get a concise summary and key concepts in the chosen language, with source references on document-based points.
- Scan a page → Practice this page: after a successful one-page scan, generate practice from exactly page 1 of that saved scan. My resources → Practice this page uses the PDF page currently selected.
- AI chat and exam-mark selection continue to work as before. English/Hindi controls apply to generated answers, not OCR language recognition.

General-topic results are not sourced. Document results include passages; a selected page never uses other pages. Whole-document requests retrieve a bounded set of relevant passages, not every page. Very long single pages can be truncated. The model can return fewer items or invalid JSON; retry with fewer questions or clearer source text. Small local models can make mistakes; verify generated questions, scores and notes against the source. No grade records are added to the database.

Open **AI Study Studio → Find books**. Enter a topic, optionally select available copies only, choose explanation language and request recommendations. The server searches the real university catalogue, then asks the configured AI model to rank only these candidates. It rejects invented or duplicate candidate numbers. If the model cannot rank, catalogue matches are clearly labelled as such. Suggestions are topic-based, not personalized from private borrowing histories. Student users can open a recommendation's catalogue search for the title/ISBN and reserve through the existing system.

Local-first behavior and the prior explicit cloud consent rules are preserved. A private document that was not authorized for cloud processing is blocked from cloud study.

## API examples

All endpoints require an access token and the existing ai.study permission; document access and book read permissions are enforced as applicable.

```http
POST /api/v1/learning/study
Content-Type: application/json

{"mode":"quiz","focus":"Machine learning","quantity":5,"language":"English","difficulty":"intermediate","cloud_consent":false}
```

Select a real, permitted document UUID and page for page-based learning:

```json
{"mode":"flashcards","document_id":"REPLACE_WITH_DOCUMENT_UUID","page":1,"quantity":5,"language":"Hindi","difficulty":"basic","cloud_consent":false}
```

```http
POST /api/v1/learning/recommendations
Content-Type: application/json

{"topic":"Python programming","available_only":true,"language":"English","cloud_consent":false}
```

## Local verification

1. Verify the existing test suite: expected 438 unit tests.
2. Open Ollama (existing qwen2.5:3b model) and run a small 3-item general-topic quiz.
3. Login as student, upload/scan a readable single page, open Practice this page, generate flashcards and notes, and verify they refer only to that page.
4. Search for an existing title in Find books; check that availability and title match the catalogue. Try a topic with no matches; there must be no invented book.
5. Test in the mobile demo mode using a test account and check that quiz controls and flashcard buttons fit the screen.
6. Verify real Gmail login in local laptop mode; this update does not change the SMTP settings.
