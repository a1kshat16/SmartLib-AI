# Librarian portal update

SmartLib has one administrator, multiple administrator-approved librarians,
and multiple students/faculty. The common /login page routes verified accounts
to /admin, /librarian, or /user. All use the existing email verification and OTP
configuration; public registration remains student-only.

## Create a librarian

1. Sign in as smartlib_admin with OTP.
2. Open Administration → Librarians → Create.
3. Select the librarian's university, enter their name, unique username, email
   and a temporary password at least 12 characters long.
4. Sign out (or use a separate browser session), enter the librarian's
   credentials at /login and verify the email using the link. The first sign-in
   may return a verification-required message. After verifying, sign in again
   and enter the six-digit OTP.
5. The account opens /librarian. Changing the URL to /admin or /user redirects
   to the librarian workspace.
6. Administrator → Librarians can edit, suspend, change role or remove a
   librarian. Removal is soft deletion: existing audit and circulation data are
   retained. Open loans, reservations or fines still block removal.

Admin → Members can also create librarians or convert a university-affiliated
member. The administrator account itself cannot be removed or reassigned.

## Permissions

Librarians are scoped to their university. They can read the member directory,
manage catalogue and inventory, issue/return/renew copies, handle reservations
and fines, export library analytics and use the AI workspace. They cannot
create or modify accounts, assign roles, manage university or library master
settings, modify borrowing policies, access the private email delivery log,
or enter the administrator dashboard. Book removal and global author/publisher editing are
reserved for administrators. Librarian permissions are constrained at the
backend to the operational allowlist, even if extra grants are added to the
database. Staff routes remain authenticated; reports are university-scoped.
The single administrator check allows operational librarians (including former
inactive librarians) but refuses additional administrator roles.

## Existing project update

Stop the running server. Extract the full ZIP separately from the configured
project. Run `apply_librarian_update.py --project PATH --check`, then run it
without --check. The installer verifies source hashes and backs up changed
files. It does not touch .env, .git, .gitignore, .venv, PostgreSQL, Redis,
storage or Docker volumes. No database migration or additional dependencies
are required. Resume with the existing launcher and configuration.

The default locally configured email OTP is unchanged. Mobile HTTP is still
demo-only, with local Mailpit as before. Real usage requires HTTPS and real
SMTP. The upgrade does not create actual librarian accounts automatically.

## Manual verification

- Create two separate librarian test accounts as administrator; verify each
  email and login OTP. Restart: the single-admin check should report both.
- Open reports and circulation under a librarian account; check member
  directory is read-only.
- Try administrator endpoints with the librarian's access token: POST /users,
  PATCH /users/{id}/status, PUT /users/{id}/role and DELETE /users/{id} must
  return 403 for valid requests. GET /portal/email-log must return 403.
- An unauthenticated request remains 401. Student self-registration must not
  accept a librarian role. Admin can deactivate and remove a disposable
  librarian with no outstanding obligations.
- Test the current laptop and trusted Wi-Fi mobile demo workflow separately.
