# Architecture and data

Updated: 2026-11-29. This describes the implemented prototype, not the proposed deployment architecture.

## Stack and components

- Python backend using standard-library `HTTPServer`/`BaseHTTPRequestHandler` and SQLite.
- Plain HTML, CSS and JavaScript frontend. No frontend build step.
- `openpyxl` for reading Excel, `pypdf` for PDF filling/verification, Pillow for image validation.
- `app/server.py`: HTTP routes with loopback default and opt-in private-IPv4 binding, page request token, exports and backups.
- `app/store.py`: schema initialization, persistence, validations, calculations and change events.
- `app/importer.py`: validated PILOTOS column mapping, provenance and source diagnostics.
- `app/catalog.py`: option validation. Versioned `forms/.../fees.json` files supply federation prices in cents; `app/form_packages.py` resolves and verifies each package.
- `app/pdf_forms.py`: mapping, template repairs, filling and read-back checks.
- `app/attachments.py`: scan validation, per-process storage and download verification.
- `app/club_config.py` and `app/branding.py`: generic club defaults, validation, uploaded logos and generated theme.
- `web/app.js`: state loading, shared interface helpers and actions.
- `web/renewal.js`: four-step preparation and process details.
- `web/seasons.js`: validated year selection, browser preference, form-package selection and year filtering. API state exposes reviewed package summaries for every registered year; new processes select the matching package, while older processes remain pinned.
- `web/gifts.js`: club-to-associate gifts with payment eligibility, standalone quota entry, review filters and CSV export. `Store.gift_eligibility` enforces the threshold on the server; delivery is not inferred from payment.
- `web/quotas.js`: renewal type chooser and dedicated quota-only annual list/CSV, using existing standalone `club_fee_payments` without creating applications or federation obligations.
- `web/club.js`: profile configuration, branding and logo upload.
- `web/style.css`, `web/brand.css`: responsive layout and branding, with generated `/theme.css` for the configured accent.

## Data model

| Table | Purpose |
| --- | --- |
| people | Associate details as JSON, source provenance and creation time |
| applications | Associate/year/type, preparation JSON, personal snapshot and version |
| payments | Incoming application payment movements |
| batches / batch_members | Recorded federation submissions and their processes |
| federation_payments | Outgoing payment movements per submission batch |
| attachments | Per-process file metadata, hash, category and preparation revision |
| settings | Club profile and defaults for this database |
| gift_campaigns | Present offered by the club per year |
| club_fee_payments | Separate annual club-fee payments/refunds for associates outside licensing processes |
| gifts | One annual gift record per associate with delivery fields and version |
| audit | Timestamped change events and details |

SQLite foreign keys are enabled per connection. Amounts use integer cents. Associate and application data are primarily JSON columns. Application/gift version checks provide some stale-edit detection; they are not comprehensive concurrency control for every entity. There are no users, login sessions or audit actor identities yet.

Process JSON stores `home_delivery` and `shipping_fee`. Charges have a `recipient` category (`federation`, `club` or `shipping`); legacy charge IDs provide backward-compatible classification. Application state exposes `federation_cents`, `club_cents` and `shipping_cents`. Federation batch obligations sum only `federation_cents`, while incoming associate balances include all charges. Club settings provide `default_shipping_fee`; opting into home delivery proposes that default and allows an override without repricing saved processes.

## Storage and isolation

- Default database: `data/club.sqlite3`. Optional private `data/instance.json` may specify its `database` path; command-line selection takes precedence.
- `--database` selects another database path. Put each club in its own directory: the database's parent also contains its `attachments/` and `branding/` folders.
- Versioned blank templates and field maps are in `forms/`; local source workbooks are selected per installation and club artwork is uploaded into private `branding/` storage. No club artwork is bundled.
- Full backup ZIP contains canonical `data/club.sqlite3`, scans, uploaded branding and the versioned forms library/registry. Preserve the source workbook separately.
- Full backups currently have no application-level encryption. Filesystem permissions and device protection are external controls.
- `data/`, `tmp/`, generated outputs, Excel files and PDFs outside the blank `forms/` library are excluded by `.gitignore`. This is repository hygiene, not access control.

## Supported source layout

- Workbook: a locally selected `.xlsx` or `.xlsm` file.
- Register: PILOTOS, headers in row 2, named records from row 3.
- A:R supplies identity/contact fields; T:Z supplies qualification-related fields. S is marked for deletion and excluded. AA and legacy annual-selection/total fields AB:BB are excluded.
- Workbook error values and formulas with broken references are reported and not used as payment or application evidence.
- Nationality and sex are absent from the mapped source columns and remain blank until completed.
- Import idempotency is based on filename/sheet/row provenance. Reimport skips existing source rows and preserves manual edits. Reordering or restructuring a source requires a deliberate reconciliation feature.
- Macros are not executed and original workbooks are not modified.

## PDF specifics

- Active `Formulario_03_LP_2027_V2.pdf`: one-page pilot template with 36 correctly linked fields; no widget-tree repair. V2 maps renamed IPPI field `F03_LP_IPPI-CARTAO`, adds instructor activation (`instructor_activation`, €100, `F03_LP_LINST`) and updates the €60 passenger bi-place insurance label. Archived `Formulario_03_LP_2027.pdf` retains its 35-field binding repair for existing v1 processes. V2 references unchanged LA/MED templates and their mappings; old package files/fingerprints are preserved.
- `Formulario_05_LA_2027.pdf`: student template, one page. Its sex dropdown incorrectly contains document types; generated copies correct the options.
- `FormularioExameMedicoDdesportivo122022.pdf`: two-page sports medical form. Only identification fields are prefilled, including repeated identification sections. Clinical answers and doctor sections remain untouched.
- Original PDF templates are preserved; generated PDFs remain interactive. Expected field values are checked after reopening. Synthetic output LP/LA and both medical pages have been rendered and visually inspected.

## Payment reconciliation

`web/payments.js` computes a read-only reconciliation from the existing `/api/state` snapshot. It merges actual license payments and standalone quota movements, retains cancellations, filters by season and optional inclusive payment date, and groups positive/refund/net integer cents by method. It excludes federation outflows and does not allocate partial receipts to licensing/club/shipping charges. Counted amounts are scoped to season/period in page memory and compared to net receipts; summary/detail CSV exports preserve the check without adding persistent reconciliation state. `lastStateRefresh` tracks when the shared state was fetched. Tests cover overlapping source IDs, refunds, canceled transactions, season/date boundaries, blank/zero counts, invalid precision, differences and exports.

An independent method-correction dialog posts to `/api/payments/method`; only `payments.method` or `club_fee_payments.method` is updated. The source-to-table mapping is fixed, payment IDs are bound parameters and the previous method is checked inside an immediate transaction. It retains all amounts/dates/references, application state and federation obligations, with an audit event for actual changes. Corrections can originate from process/quota histories or the reconciliation detail list. Tests cover both ledgers with matching IDs, refunds/cancellations/submissions, stale edits, invalid methods, no-op requests and HTTP/UI integration.

## Attachment behavior

PDF/JPEG/PNG scans are accepted up to 20 MB. File contents are validated and SHA-256 is checked on download. New signed-license and medical uploads use `<license-number>_form_<year>_<uuid>` and `<license-number>_exam_<year>_<uuid>` filenames with the validated file extension. The process snapshot's pilot name is the fallback when no usable license number is available. Identity components are converted to safe ASCII filename characters; UUIDs keep revisions separate. Other categories retain UUID filenames. Original upload names remain in metadata, existing stored files retain their names, and exports preserve the recorded storage names. Uploads preserve earlier files rather than overwriting them. Club-logo uploads accept PNG/JPEG up to 5 MB. Content validation is not malware scanning or a PDF sanitization system.

Application state derives signed-form receipt from either explicit confirmation or a signed-license scan matching the current preparation revision. Older signed revisions remain archived and are identified explicitly in blockers. Medical scan receipt is exposed separately from manually reviewed examination dates/validity. Photo receipt is tracked but is not a submission blocker.

Before a new federation batch is created, both LP and LA require a medical-category attachment as well as valid medical dates. Batch validation reads the latest medical attachment and checks its stored hash; missing, inaccessible or modified files abort the submission. A supplied `medical_received` flag is not trusted instead of attachment metadata. Upload category selection is the administrator's declaration that the final exam is signed; the application does not verify physician signatures or clinical conclusions.

`app/medical_dates.py` provides the six-calendar-month medical-expiry default for saves with an issue date and blank expiry. The wizard proposes the same date immediately, handles month ends/leap years, keeps manual and saved expiry values, and offers an explicit recalculation button. Date arithmetic uses UTC calendar components in JavaScript to avoid timezone shifts. Existing records are not repriced or rewritten on startup.

## Current request and synchronization behavior

The server defaults to `127.0.0.1`. An explicit `--host` (launcher `-ListenAddress`) may select a specific RFC1918 IPv4 address of the hosting computer; wildcard/public/IPv6/hostname values are rejected. The Host allowlist accepts loopback names and the configured address, each with the configured port, rather than arbitrary Host headers. Binding to a private address listens on that interface, so use that address in both browsers. Firewall source-IP restrictions are configured externally, not enforced by the page token. A process-wide token is inserted into the served HTML and sent with API requests. Any client able to retrieve the HTML receives that token: it does not establish user identity or permissions. LAN traffic uses HTTP and clients have full access; no automatic cross-browser refresh is implemented.

The frontend loads `/api/state` on startup and after its own successful mutations. There is no polling, event stream or automatic notification of another browser's changes. The single-threaded HTTP server handles one request at a time; a large upload/export can delay other work. The project has not been validated for concurrent operational use.

## Verification history

The current regression suite passed 87 Python tests plus the JavaScript Portuguese-date, medical-date, year-selection and quota-summary and canceled-process deletion checks. Coverage includes LP V2 checkbox/widget round-trips and archived-revision preservation, mandatory final medical-exam uploads, optional home-delivery shipping and federation charge separation, optional-photo submission, current versus earlier signed scans, medical scan receipt/date separation, year-specific form/fee selection and exports, fees, payment/refund behavior, submission checks, personal-data snapshot refresh, frozen submitted snapshots, card ordering, import idempotency, legacy-date normalization/review, scan revisions, upload/download/backup paths, club-gift eligibility across years, standalone quota payments, club defaults, logo isolation and legacy configuration migration.

Browser checks used isolated fictitious records for the renewal wizard, PDF generation, scan upload, incoming payment reconciliation, gift delivery/year separation, generic club identity/theme, and separate pilot/student default fees. This is functional verification, not a security audit, load test or two-operator acceptance test.
