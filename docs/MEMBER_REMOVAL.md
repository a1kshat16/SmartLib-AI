# Administrator member removal

This update extends the existing account/OTP release. It does not change the database schema, dependencies, SMTP configuration, Ollama configuration, or student registration.

## Install over your existing working Windows project

1. Stop SmartLib with Ctrl+C. Leave Docker Desktop running.
2. Extract the member-removal update ZIP into a separate Downloads folder named SmartLib_Member_Removal_Update. Do **not** extract over the Desktop project.
3. From PowerShell, run these commands:

```powershell
cd "$env:USERPROFILE\OneDrive\Desktop\smartlib-fullstack"
$Update = "$env:USERPROFILE\Downloads\SmartLib_Member_Removal_Update"
py -3.12 "$Update\apply_member_removal_update.py" --project "." --check
py -3.12 "$Update\apply_member_removal_update.py" --project "."
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
python -m pytest backend/tests/unit -q
.\start.ps1
```

Run the apply command only if the check passes. The installer backs up replaced source files in .smartlib-backups; it does not copy or modify .env, .venv, uploaded storage or the database. A local source conflict stops installation before changes.

If using the complete project ZIP instead of the small update ZIP, set $Update to the separate extracted smartlib-fullstack directory containing the installer.

## Use the feature

Sign in as the sole administrator, complete OTP, open Members, search for the student or faculty member, click **Remove member**, review the account name and confirm. A removed account is inactive, removed from normal member lists and blocked from signing in, refreshing tokens or using authenticated APIs. Its record and loan/fine/audit history remain in PostgreSQL. Its email and username remain reserved; there is no permanent erase/restore/re-registration option in this update.

The only administrator and legacy university administrator roles cannot be removed. The super administrator can remove an operational librarian subject to the same outstanding-obligation checks. Students, faculty and non-super-admin staff cannot call the deletion endpoint.

To avoid leaving unresolved library obligations behind, a member with active/overdue loans, pending/ready reservations, or an outstanding fine receives a clear error. Return/settle loans, cancel reservations and settle fines before retrying. To block access immediately, use the existing Change status > suspended action, then settle the member's obligations and remove the account.

## API

`DELETE /api/v1/users/{user_id}` requires the super-administrator's bearer token and user.manage permission. Returns 204 on success, 401 without valid authentication, 403 for a forbidden caller or protected account, 404 for a missing/removed account, 409 for open obligations.

## Test on your laptop

- Create a disposable test student account, sign in with OTP in a separate browser, then remove this account from the admin portal.
- Confirm that the member disappears, the member's existing session fails on the next authenticated request, and a fresh login fails. Check the administrator's own row has no remove option.
- Try removing a test member who has a reservation or unreturned book. Confirm the conflict appears and the member remains.
- With Docker running and the existing **development/demo** database initialized, the optional focused API integration test command is:

```powershell
python -m pytest backend/tests/integration/test_management_api.py -k "removes_member or member_removal" -q
```

Use test accounts, not genuine student accounts, for destructive tests. A full live database integration and browser test of this new feature are still to be verified on the installed computer.
