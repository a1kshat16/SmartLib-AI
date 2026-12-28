# SmartLib API reference

Base URL: http://127.0.0.1:8000. Interactive Swagger: /docs. Import postman/SmartLib_OpenAPI.json into Postman.

| Method | Path | Summary |
|---|---|---|
| GET | `/api/v1/system/health` | Health |
| GET | `/api/v1/system/ready` | Readiness |
| GET | `/api/v1/system/info` | System Info |
| POST | `/api/v1/auth/login` | Login |
| POST | `/api/v1/auth/refresh` | Refresh |
| GET | `/api/v1/auth/me` | Get Me |
| POST | `/api/v1/auth/logout` | Logout |
| POST | `/api/v1/auth/change-password` | Change Password |
| POST | `/api/v1/users` | Create User |
| GET | `/api/v1/users` | List Users |
| GET | `/api/v1/users/{user_id}` | Get User |
| PATCH | `/api/v1/users/{user_id}` | Update User |
| DELETE | `/api/v1/users/{user_id}` | Remove Member (administrator only; soft deletion) |
| PATCH | `/api/v1/users/{user_id}/status` | Change Status |
| PUT | `/api/v1/users/{user_id}/role` | Change Role |
| GET | `/api/v1/roles` | List Roles |
| GET | `/api/v1/permissions` | List Permissions |
| POST | `/api/v1/universities` | Create Resource |
| GET | `/api/v1/universities` | List Resources |
| GET | `/api/v1/universities/{resource_id}` | Get Resource |
| PATCH | `/api/v1/universities/{resource_id}` | Update Resource |
| POST | `/api/v1/colleges` | Create Resource |
| GET | `/api/v1/colleges` | List Resources |
| GET | `/api/v1/colleges/{resource_id}` | Get Resource |
| PATCH | `/api/v1/colleges/{resource_id}` | Update Resource |
| POST | `/api/v1/departments` | Create Resource |
| GET | `/api/v1/departments` | List Resources |
| GET | `/api/v1/departments/{resource_id}` | Get Resource |
| PATCH | `/api/v1/departments/{resource_id}` | Update Resource |
| POST | `/api/v1/libraries` | Create Resource |
| GET | `/api/v1/libraries` | List Resources |
| GET | `/api/v1/libraries/{resource_id}` | Get Resource |
| PATCH | `/api/v1/libraries/{resource_id}` | Update Resource |
| POST | `/api/v1/authors` | Create Resource |
| GET | `/api/v1/authors` | List Resources |
| GET | `/api/v1/authors/{resource_id}` | Get Resource |
| PATCH | `/api/v1/authors/{resource_id}` | Update Resource |
| POST | `/api/v1/publishers` | Create Resource |
| GET | `/api/v1/publishers` | List Resources |
| GET | `/api/v1/publishers/{resource_id}` | Get Resource |
| PATCH | `/api/v1/publishers/{resource_id}` | Update Resource |
| POST | `/api/v1/categories` | Create Resource |
| GET | `/api/v1/categories` | List Resources |
| GET | `/api/v1/categories/{resource_id}` | Get Resource |
| PATCH | `/api/v1/categories/{resource_id}` | Update Resource |
| POST | `/api/v1/books` | Create Book |
| GET | `/api/v1/books` | List Books |
| GET | `/api/v1/books/isbn/{isbn}` | Lookup Isbn |
| GET | `/api/v1/books/{book_id}` | Get Book |
| PATCH | `/api/v1/books/{book_id}` | Update Book |
| DELETE | `/api/v1/books/{book_id}` | Delete Book |
| GET | `/api/v1/books/{book_id}/availability` | Book Availability |
| POST | `/api/v1/shelves` | Create Shelf |
| GET | `/api/v1/shelves` | List Shelves |
| GET | `/api/v1/shelves/{shelf_id}` | Get Shelf |
| PATCH | `/api/v1/shelves/{shelf_id}` | Update Shelf |
| PATCH | `/api/v1/shelves/{shelf_id}/status` | Change Shelf Status |
| POST | `/api/v1/book-copies` | Create Copy |
| GET | `/api/v1/book-copies` | List Copies |
| GET | `/api/v1/book-copies/barcode/{barcode}` | Lookup Barcode |
| GET | `/api/v1/book-copies/accession/{number}` | Lookup Accession |
| GET | `/api/v1/book-copies/{copy_id}` | Get Copy |
| PATCH | `/api/v1/book-copies/{copy_id}` | Update Copy |
| PATCH | `/api/v1/book-copies/{copy_id}/status` | Change Copy Status |
| PATCH | `/api/v1/book-copies/{copy_id}/location` | Relocate Copy |
| POST | `/api/v1/book-copies/{copy_id}/inspect` | Inspect Copy |
| GET | `/api/v1/labels/{copy_id}/barcode` | Get Barcode Image |
| GET | `/api/v1/labels/{copy_id}/qr` | Get Qr Image |
| GET | `/api/v1/labels/resolve` | Resolve Qr |
| POST | `/api/v1/borrowing-policies` | Create Policy |
| GET | `/api/v1/borrowing-policies` | List Policies |
| GET | `/api/v1/borrowing-policies/{policy_id}` | Get Policy |
| PATCH | `/api/v1/borrowing-policies/{policy_id}` | Update Policy |
| GET | `/api/v1/circulation/eligibility/{user_id}` | Check Eligibility |
| POST | `/api/v1/loans/issue` | Issue Book |
| GET | `/api/v1/loans` | List Loans |
| GET | `/api/v1/loans/my` | My Loans |
| GET | `/api/v1/loans/overdue` | Overdue Loans |
| GET | `/api/v1/loans/{loan_id}` | Get Loan |
| POST | `/api/v1/loans/{loan_id}/return` | Return Book |
| POST | `/api/v1/loans/{loan_id}/renew` | Renew Book |
| GET | `/api/v1/loans/{loan_id}/renewals` | Renewal History |
| POST | `/api/v1/reservations` | Reserve |
| GET | `/api/v1/reservations` | List Reservations |
| GET | `/api/v1/reservations/my` | My Reservations |
| POST | `/api/v1/reservations/refresh` | Refresh Reservations |
| GET | `/api/v1/reservations/{reservation_id}` | Get Reservation |
| POST | `/api/v1/reservations/{reservation_id}/cancel` | Cancel Reservation |
| GET | `/api/v1/fines` | List Fines |
| GET | `/api/v1/fines/my` | My Fines |
| GET | `/api/v1/fines/{fine_id}` | Get Fine |
| POST | `/api/v1/fines/{fine_id}/payments` | Record Payment |
| GET | `/api/v1/fines/{fine_id}/payments` | Payment History |
| POST | `/api/v1/fines/{fine_id}/waive` | Waive Fine |
| POST | `/api/v1/loans/{loan_id}/lost` | Lost Book |
| POST | `/api/v1/loans/{loan_id}/damage-fine` | Damage Fine |
| POST | `/api/v1/book-transfers` | Request Transfer |
| GET | `/api/v1/book-transfers` | List Transfers |
| GET | `/api/v1/book-transfers/{transfer_id}` | Get Transfer |
| POST | `/api/v1/book-transfers/{transfer_id}/approve` | Approve Transfer |
| POST | `/api/v1/book-transfers/{transfer_id}/dispatch` | Dispatch Transfer |
| POST | `/api/v1/book-transfers/{transfer_id}/receive` | Receive Transfer |
| POST | `/api/v1/book-transfers/{transfer_id}/cancel` | Cancel Transfer |
| POST | `/api/v1/book-transfers/{transfer_id}/reject` | Reject Transfer |
| GET | `/api/v1/search/books` | Search Books |
| POST | `/api/v1/auth/forgot-password` | Forgot |
| POST | `/api/v1/auth/reset-password` | Reset |
| POST | `/api/v1/auth/send-verification` | Send Verification |
| POST | `/api/v1/auth/verify-email` | Verify |
| POST | `/api/v1/auth/login-otp` | Verify Login Otp |
| POST | `/api/v1/auth/register` | Register |
| POST | `/api/v1/auth/verify-registration` | Verify Registration |
| GET | `/api/v1/learning/config` | Learning Config |
| GET | `/api/v1/learning/documents` | List Documents |
| POST | `/api/v1/learning/documents` | Upload Document |
| GET | `/api/v1/learning/documents/{document_id}` | Document Detail |
| DELETE | `/api/v1/learning/documents/{document_id}` | Delete Document |
| GET | `/api/v1/learning/documents/{document_id}/pages/{page_number}` | Get Page |
| GET | `/api/v1/learning/documents/{document_id}/file` | Document File |
| POST | `/api/v1/learning/scan` | Scan Page |
| POST | `/api/v1/learning/ask` | Ask |
| POST | `/api/v1/learning/study` | Generate quiz, flashcards or revision notes |
| POST | `/api/v1/learning/recommendations` | Rank real catalogue matches for a study topic |
| GET | `/api/v1/learning/sessions` | Sessions |
| GET | `/api/v1/learning/sessions/{session_id}` | Session History |
| GET | `/api/v1/portal/libraries` | Libraries |
| GET | `/api/v1/portal/admin-overview` | Admin Overview |
| GET | `/api/v1/portal/my-loans` | My Loans |
| GET | `/api/v1/portal/notifications` | Notifications |
| POST | `/api/v1/portal/notifications/{notification_id}/read` | Mark Read |
| GET | `/api/v1/portal/email-log` | Email Log |
| POST | `/api/v1/portal/email-log/{notification_id}/retry` | Retry |
| GET | `/` | Root |
