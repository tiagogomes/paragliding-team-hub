# Developer handoff

## Application

Local Portuguese-language paragliding club manager with selective annual license processes, editable PDF generation, signed scan storage, payment/federation/card tracking, club gifts and configurable private club identity. See [requirements](REQUIREMENTS.md), [architecture](ARCHITECTURE.md) and the root [operating guide](../README.md).

## Run and storage

- Python 3.11+ with the dependencies in `requirements.txt`; plain browser frontend with no build step.
- Start with `Start-ClubManager.ps1` or `python -m app.server`.
- The default database is `data/club.sqlite3`. A private `data/instance.json` can select a `database` path; `--database` overrides it.
- Keep each club's database in a separate directory. Adjacent `attachments/` and `branding/` folders store its scans and uploaded logos.
- New signed-license and medical uploads use safe readable filenames: license number (falling back to the process snapshot's pilot name), `form`/`exam`, year and UUID. Other categories and existing uploads retain their previous naming. Original names, attachment IDs and checksum verification remain independent of the disk name.
- New installations contain no club identity, artwork, associate records or selected workbook. Local configuration and data are not repository content.

## Workflow invariants

The licensing year is selected in the sidebar, persisted in browser storage and used by dashboard/list/export/batch views and new preparations. `web/seasons.js` selects the active package when its year matches; otherwise it selects the latest reviewed revision for the requested year. The backend uses the same preference when no package ID is supplied. Missing-year packages block preparation with an explicit message. Changing the selected year never changes saved processes.

- Processes are explicitly selected per associate/year/LP or LA; modalities may have multiple selections.
- The active 2027 package is `fpvl/2027/v2` with the supplied LP V2 original. New processes use its instructor-activation topic (€100), renamed IPPI field and passenger-insurance label. LA/MED reuse the archived templates. Existing v1 processes remain pinned and are not migrated or repriced; V2 needs no LP widget-tree repair. Both original revisions must remain available for backups and exports.
- Personal, organization and price snapshots preserve the prepared PDF data. Draft refresh is version-checked; submitted snapshots are frozen.
- Date validation at save accepts ISO or day-first slash/dash/dot calendar dates and normalizes to ISO. Renewal saving validates all associate dates, including identity-document dates absent from the wizard. Invalid values raise a field-specific review error and roll back the save. Past dates retain their original meaning; date normalization does not renew documents or rewrite submitted snapshots.
- `web/dates.js` handles explicit Portuguese text date inputs and ISO conversion at submission. The shared input renderer and displayed histories use `dd/mm/yyyy` regardless of browser regional settings. Medical auto-expiry converts through ISO arithmetic and returns Portuguese display text. `app/date_display.py` formats CSV date/timestamp columns; archival JSON and persisted records remain ISO. Free-text notes/reference fields are never date-formatted.
- `Store.form_blockers` is the shared required-license-data check, returned as `form_blockers` per process and reused in the submission checklist. The wizard saves incomplete drafts but skips download and lists missing fields. `/api/pdf` enforces this check for LP/LA, before generation/auditing, including direct downloads. Medical questionnaire generation remains separate. Payment and signed/medical document receipt must not be prerequisites for preparing a form for signature.
- The process detail page flags differences from current associate data. **Atualizar dados para a ficha** refreshes an active, unsubmitted draft through normal validation. If PDF data changes, earlier signed scans remain archived and the current signed-form flag is cleared.
- Payments, document receipt, submission, card arrival/delivery and gift delivery are distinct events. Monetary amounts use integer cents.
- `web/payments.js` supplies the read-only **Conferência de pagamentos** view. `incomingPayments` combines application payments (including canceled applications) and standalone quota entries by season, filtered by inclusive ISO paid dates. `summarizePayments` groups integer cents by method; unknown historical methods fall into Outro and remain visible in detailed exports. Federation outflows are excluded. Temporary counts are keyed by year/date range in page memory; summary CSV captures counts/differences and detailed CSV captures the ledger. Refresh fetches `/api/state` without clearing counts; `lastStateRefresh` records consultation time. No reconciliation table or financial writes are added.
- Separate **Corrigir método** actions in that module open a method-only editor from license/refund, quota and reconciliation histories. `POST /api/payments/method` calls `Store.correct_payment_method` with `source` (`license`/`quota`), `payment_id`, `expected_method` and `method`. `BEGIN IMMEDIATE` and the expected-method check prevent overwriting a concurrent correction. Audit includes source, payment ID, old/new method, amount and paid date; no-op saves do not duplicate audit events. Canceled/submitted records remain correctable because this does not change monetary amounts, PDF revisions or submissions. Extra amount/date fields are not used by the endpoint.
- Federation obligations exclude club fees and optional card postage. Shipping is opt-in per process (`home_delivery`, `shipping_fee`) with club `default_shipping_fee` and editable per-process amount. Charges classify their recipient; legacy IDs preserve historical classification. Read [PROCESS_CHARGES.md](PROCESS_CHARGES.md). Annual reuse does not copy shipping choices or prices.
- Photo receipt is optional and never blocks sending LP/LA processes. Signed-license uploads must match the current preparation revision; state derives current scan receipt so draft checkbox changes cannot lose an existing current scan. Missing-current-signature warnings distinguish older uploaded revisions. Medical uploads are acknowledged independently of manually reviewed examination date/validity; the detail page links directly to those fields.
- Medical expiry defaults to six calendar months after the entered issue/exam date, clamped at month end. The server fills a blank expiry on save; the wizard proposes it immediately. Manual/saved values remain editable and preserved, with explicit **Calcular seis meses** recalculation. No issue date or clinical details are inferred from uploads. Tests cover leap years, month ends, blank dates and overrides.
- Final medical-exam upload is mandatory before LP/LA submission. `blockers` requires medical attachment metadata; batch creation also verifies the latest stored medical file/hash. Dates or user-supplied receipt flags do not bypass the requirement. Draft preparation stays available before upload, quota-only renewal stays exempt, and photos stay optional.
- Cancellation is audited and reversible through reopening. It preserves snapshots, scans, payments and any submitted batch. Completed card-delivered processes cannot cancel.
- `POST /api/applications/delete` requires cancellation, a matching version, explicit boolean confirmation and no submission/batch/card history. `BEGIN IMMEDIATE` serializes validation/deletion with cancellation. Audit retains removed payment/document metadata; attachment/payment/application rows are removed transactionally and scans unlinked after commit. Failed file cleanup is reported and audited. Allocate new application IDs above both existing IDs and historical application audit IDs. The canceled-detail UI explains deletion, requires confirmation, then opens a replacement wizard using the current package. Associate/standalone quota/gift records are untouched; funds are not refunded or transferred. No automatic deletion or migration of live data occurs.
- Cancelled processes cannot be edited, receive positive payments, generate PDFs, add scans, join batches or update cards. Refund movements remain possible. Dashboard/actionable filters and reusable annual choices exclude cancellations.
- Club gifts require net payments reaching a positive same-year club fee; full licensing settlement is unnecessary. Standalone quota movements support associates without licensing processes. Delivery remains separately confirmed, once per associate/year. See [club gifts](CLUB_GIFTS.md).
- **Novo processo** offers license or quota-only renewal. `web/quotas.js` exposes standalone annual fees, net payment balances, refunds, CSV and gift actions. It reuses `club_fee_payments`; no application, medical/document requirement, PDF, shipping or federation record is created. It works for any supported year value independently of form availability. The default quota uses `default_club_fee_lp`, adjustable before the first standalone payment.

## Forms and archives

Reviewed original blank forms, field maps, fees, manifests and checksums live under `forms/`. Applications pin a package ID and fingerprint. Keep checksummed JSON files byte-identical; Git attributes disable normalization for them. Read [the form-library guide](../forms/README.md) before adding another year or revision.

Annual ZIP archives contain CSV reports, exact JSON records, scans, uploaded branding and form packages. `renewal-base.json` imports associates and prior choices, preserving existing corrections without rolling payments, evidence or delivery status into new processes. UUIDs provide club/person identity; previews are bound to payload and database state. See [annual archives](ANNUAL_ARCHIVES.md).

`prepare_base` handles legacy date text before strict validation. Preview warnings identify fields normalized from supported local formats or left blank with original text preserved in notes. Existing records remain untouched. Preview hashes bind the original payload, so changing an invalid date after preview still invalidates confirmation. Exact annual exports retain original source text.

Full backups include canonical `data/club.sqlite3`, attachments, uploaded branding and forms. Restoration should select the restored database explicitly; annual base import is not an exact database restore.

## Validation

```powershell
python -m unittest discover -s tests -v
node --check web/app.js
node --check web/renewal.js
node --check web/gifts.js
node --check web/club.js
node --check web/annual.js
node --check web/seasons.js
node tests/test_seasons.js
node tests/test_quotas.js
node tests/test_medical_dates.js
```

Tests use temporary databases and synthetic associates. For manual browser QA, use a separate database directory and port. The form tests exercise the actual blank templates and field values; rendered outputs should also be reviewed when adapting a package.

## Deployment limits

The prototype defaults to loopback. Opt-in `--host` / launcher `-ListenAddress` binds to a specific private IPv4 and adds it to the exact Host/port allowlist. Operators configure the Private-profile firewall rule with the partner laptop's remote IP; the app does not manage firewall rules. LAN access intentionally has no login or TLS and grants all permitted clients full access. The embedded request token is not user authentication. Named users, permissions, authenticated hosting, automatic cross-browser updates and comprehensive concurrency/idempotency controls are pending. Refresh manually to see another operator's saved changes. Read [deployment and security](DEPLOYMENT_AND_SECURITY.md). Medical scans and identity records require private storage and deliberate access/retention policies.
