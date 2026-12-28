# Phase 7 — Reports & analytics

The existing administrator can open **Administration → Reports & analytics**.
Choose UTC dates or one of the preset date ranges and apply. The default is
30 calendar days, including today; the maximum is 366 calendar days.
Today ends at the report generation time. The date range is independent of
the current status snapshot.

- Selected dates: loan issues, completed returns (including books issued before
  the range), all reservation requests, unique borrowers, student-role borrowers,
  and new student-role users. These are activity indicators, not physical visits.
- Top ten borrowed titles and top ten requested titles are separately ranked.
  All reservations count as requests, even if later cancelled or expired.
- Payments received are sums of actual payment records using payment timestamps.
  Outstanding fines are current balances less payments and waivers.
  Values are grouped by their recorded currency, without conversion.
- Current inventory, overdue loans, open loans, waiting reservations, active
  students: current figures regardless of the selected dates.
- **Excel** downloads a genuine .xlsx workbook with seven worksheets. **PDF**
  downloads a paginated report. XLSX preserves Unicode titles and stores
  formula-looking strings as text. The PDF uses portable core fonts, so
  unsupported characters may appear as question marks; Excel preserves them.
- Backend enforces analytics.read on each report and report.export on each
  export. The single existing super administrator can report across libraries.
  Non-global administrative permissions remain university-scoped.

## Circulation — scan a label

In **Inventory**, download a copy's QR or barcode label using its existing
label action. In **Circulation → Issue a book**, select a member and the
identifier type (accession, barcode or QR). Type an accession, scan/paste
a barcode, or scan/paste a QR code using a keyboard scanner or external
phone QR reader. QR text has the form `smartlib:copy:<UUID>` and resolves
through the existing authorized endpoint. This is not a built-in live
camera QR decoder. Normal borrower eligibility, tenant and copy availability
checks still run on issue.

## API

- GET /api/v1/portal/admin-analytics?start=2026-12-01&end=2026-12-28
- GET /api/v1/portal/admin-analytics/export/xlsx?start=2026-12-01&end=2026-12-28
- GET /api/v1/portal/admin-analytics/export/pdf?start=2026-12-01&end=2026-12-28

No new dependencies or database migrations. Existing database, local storage,
.env and installed Python environment are retained when using the updater.
