# Account upgrade — existing installation (no database reset)

For the later librarian update see [Librarian portal](LIBRARIAN_PORTAL.md), which supersedes the original two-dashboard staff restriction below.

This release adds a shared sign-in page, verified student registration, email OTP
login, and an application-level single-administrator policy. It keeps the two
authorized dashboards separate. Existing user passwords, uploaded files, books,
loans, settings and Docker volumes are preserved.

## Install over your working mobile-enabled project

1. Stop the current SmartLib process with Ctrl+C. Leave Docker Desktop running.
2. Extract the **new ZIP into a separate folder** (e.g.
   C:\Users\you\Downloads\SmartLib_Account_Update\smartlib-fullstack).
   Do not overwrite your existing desktop folder with the fresh archive.
3. In your existing project's VS Code PowerShell terminal, run these commands,
   using your actual extraction path:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
$Update = "$env:USERPROFILE\Downloads\SmartLib_Account_Update\smartlib-fullstack"
python "$Update\apply_account_update.py" --project "." --check
python "$Update\apply_account_update.py" --project "."
.\start.ps1
```

If you use mobile mode, run .\start.ps1 -Mobile instead of .\start.ps1.
The updater checks original source hashes and stops if local source files were
modified, backs up changed files (including private .env) in the existing
project's .smartlib-backups folder, copies source and compiled frontend assets,
and changes only OTP/registration config in .env. It does not run migrations,
reseed accounts, delete files or recreate Docker volumes. The old frontend assets
can remain because the new index references newly hashed assets.

## Common login and student sign-up

- /login: both the existing smartlib_admin and all members enter their existing
  credentials, then submit the six-digit email code (expires in five minutes,
  one-time use, five attempts).
- /register: requires name, username, email and a password of 12–128 characters.
  The server stores an expiring pending registration in Redis and sends a
  one-time confirmation link. Only the confirmed email creates the database
  user. The new account is always a verified student and belongs to the
  designated administrator's active university. There is no role picker.
- /admin/login and /user/login remain compatible redirects to /login.
- Roles determine which dashboard opens; server-side authorization remains
  enforced. The one seeded smartlib_admin is the only privileged account.
  Staff promotions/creation are rejected by the user-management API; the
  startup checks the existing database contains exactly the one active
  super_admin assignment. It refuses to start if unexpected legacy staff
  assignments are present; it never silently deletes or demotes accounts.
- Administrator → Members may still create student/faculty accounts, edit and
  suspend them. An admin-created (unverified) account receives a verification
  link after correct password entry; after confirming, sign in again for OTP.
  Public registration cannot create a faculty or administrator account.
- Startup refuses unexpected privileged assignments; direct database changes
  are outside the application policy. No database migration is needed.

## Local email and real email

The updater enables SMTP_LOGIN_OTP=true and SELF_REGISTRATION_ENABLED=true.
Keep SMTP_ENABLED=true. Default Mailpit captures code and confirmation emails
locally at http://127.0.0.1:8025 on the laptop. It does not send actual external
messages, including for addresses typed during registration. Do not expose
Mailpit to the internet. Use the latest email; previous links/codes can expire.
If SMTP is unavailable, sign-in cannot complete until email service is fixed.

For real email, follow the SMTP configuration in README.md, replace the demo
accounts' addresses with your actual authorized email addresses via
scripts.set_account_email, and use trusted HTTPS. Mobile demo HTTP forces local
SMTP and local AI. For real university enrollment, set REGISTRATION_EMAIL_DOMAIN
to an institution's approved domain (e.g. college.edu, without @), or disable
self-registration and let the administrator create approved accounts. Email
verification alone is not verification of enrollment or academic identity.
The default permits demo self-registration.

## Test checklist
1. Start the app and see "Single administrator verified".
2. Open /register, use a new test username and email, and confirm via Mailpit.
   Verify the account appears in Admin → Members only after confirmation.
3. Sign in, check there is no dashboard until the OTP is entered, test an
   incorrect code, then use the correct code.
4. Sign out and sign in as smartlib_admin using the same page and its code.
   Ensure the admin workspace opens; a student must never open /admin.
5. Request a registration with a duplicate username; confirm it is rejected.
6. Verify password reset, scanning, catalogue, and mobile mode still work.
7. Use the server's printed URL to open links. Mailpit remains laptop-only.

A fresh installation can use setup.ps1 as before. If SMTP becomes temporarily
unavailable, repair the relay/Mailpit first; for an isolated local recovery
only, a trusted operator can temporarily set SMTP_LOGIN_OTP=false and restart,
then re-enable it after repair. Self-registration is disabled while OTP is off.
