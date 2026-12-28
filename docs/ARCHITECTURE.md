# SmartLib AI — Architecture

```mermaid
flowchart LR
    U[Student or faculty portal] --> F[React / TypeScript]
    A[Administrator portal] --> F
    F -->|Same origin REST API| B[FastAPI]
    B --> RB[JWT authentication and scoped RBAC]
    RB --> C[Catalogue / circulation / accounts]
    RB --> L[Learning / OCR / retrieval]
    C --> P[(PostgreSQL 17 + pgvector)]
    L --> P
    L --> S[Private file storage]
    L --> O[Local Ollama]
    L -. Explicit consent .-> G[Optional Gemini]
    RB --> R[(Redis: tokens and challenges)]
    C --> N[Notification records]
    N --> W[Notification worker]
    W --> M[SMTP / Mailpit]
    R --> W
```

## User and administrator boundaries
One shared sign-in routes members, librarians and the administrator to distinct protected dashboards. Student registration accepts no client role or university; it creates a student only after an expiring email confirmation. The database keeps existing tables. Additional administrator role assignment is denied, only the administrator appoints librarians, and the launcher verifies exactly one active designated administrator. FastAPI verifies JWTs and evaluates permissions, university scope and, where applicable, library access. Tokens are stored in browser sessionStorage for the local development workflow, not as production-hardened HttpOnly session cookies. API permissions remain authoritative. Email verification, reset and optional SMTP login challenges use expiring one-time Redis tokens. Passwords are hashed with Argon2.

## Learning workflow
A private PDF is validated, stored and parsed with PyMuPDF. Text is split into bounded page-associated chunks. A selected document is searched by lexical matching and optional pgvector-compatible 384-dimensional Ollama embeddings; relevant excerpts and metadata form the prompt. Replies and citations are associated with a conversation. Retrieval applies access controls before generation.

For camera scanning, the browser requests permission, captures a frame within the page guide or accepts an uploaded photo. The user confirms exactly one page; vision-assisted processing checks that claim when configured. Text is extracted by Tesseract or the configured vision provider. The service stores a one-page document and generates the summary, key points and questions/answers. Follow-up chat explicitly targets page 1 of that scan. The OCR-only path cannot independently guarantee that the photo contains only one page. Model answers are not guaranteed correct. PDFs and photos are not sent to a cloud provider without required consent.

## Email and circulation
PostgreSQL maintains circulation, reservations, fines and notifications. The worker sends transactional events and periodically checks due/overdue loans. Reservation expiry runs in a separate process. SMTP failures are tracked and retried. Delivery is at-least-once, so in rare failure conditions duplicate email is possible. Mailpit is the safe local default; replace with a trusted authenticated SMTP relay for real delivery. The worker must be running for queued notices.

## Persistence and deployment
PostgreSQL uses 47 registered schema tables from the original backend; Redis supports temporary state. Uploaded files live in application storage, not public static URLs. Soft deletion and operational audit may retain historical records; define institutional retention and deletion policies before real deployment. Normal setup ports are API 8000, PostgreSQL 5436, Redis 6381, Mailpit SMTP 1025 and inbox 8025, bound to localhost. Do not expose development services publicly.
