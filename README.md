# Club Manager

Local club management prototype with configurable club identity, renewal defaults and annual gifts. The interface is in Portuguese. All information stays in a SQLite database on this computer. The current licensing templates and federation prices are for FPVL 2027.

Project knowledge, requirements, architecture and next steps are indexed in [docs/README.md](docs/README.md). For the proposed two-person renewal/payment workflow, see [deployment and security](docs/DEPLOYMENT_AND_SECURITY.md). Authentication, shared-network deployment and automatic cross-browser updates are proposed work, not current capabilities.

## Start on Windows

For a new installation, clone this repository and install Python 3.11+ and the dependencies:

```powershell
git clone https://github.com/tiagogomes/paragliding-team-hub.git
cd paragliding-team-hub
python -m pip install -r requirements.txt
```

The repository contains the application, documentation and blank federation/medical templates. Associate spreadsheets, live databases, scans, annual exports and backups are intentionally excluded. A fresh clone starts with an empty club database.

Open PowerShell in this folder and run:

```powershell
.\Start-ClubManager.ps1
```

The launcher opens http://127.0.0.1:8765 in your browser. Keep its PowerShell window open while using the app. Stop with Ctrl+C. If the server is already running, open that address instead of starting a second instance.

Existing installations retain their configured database and club identity.

Saving associates or renewal preparations accepts valid dates in ISO (`2020-08-19`) or day-first format (`19/8/2020`, also dash/dot separators), storing them in ISO format. This also covers identity-document dates inherited from older imports. Invalid dates identify the field to correct; conversion preserves the actual date, including an expiry already in the past.

All date-entry fields and dates displayed in the app use **dd/mm/yyyy**, independent of the laptop's browser region. Type dates such as `19/08/2020`; invalid calendar dates are rejected. CSV reports also use Portuguese dates (timestamps retain their time and timezone). Database/API records and archival JSON keep ISO dates for sorting, calculations and reliable reimport. Prefilled PDF dates already use the Portuguese format.

### Optional private-network access

Stop the existing server with Ctrl+C. Find the hosting computer's private IPv4 address with `ipconfig`, then start with that address (example):

```powershell
.\Start-ClubManager.ps1 -ListenAddress 192.168.1.10
```

Both browsers then open `http://192.168.1.10:8765`. Use the hosting computer's address in the command and URL; use the partner laptop's address as the allowed **remote IP** in the Windows Firewall inbound TCP 8765 rule, scoped to the Private profile. Remove or narrow any broader rules that also allow this port. No firewall changes are made by the launcher. Keep the host awake and both devices on a network without client isolation. If the host's address changes, restart with its new address; if the partner's address changes, update the rule.

LAN mode deliberately has no authentication or HTTPS: every client the firewall permits has full access, including scans, payments and backups. The request token is not a login. Keep this mode on the trusted private network, without router port forwarding or a public tunnel. Refresh each browser to see another operator's saved changes; automatic synchronization is not implemented. Both browsers use the database on the host; do not copy it to the partner's laptop for shared work. Local-only mode remains the default when `-ListenAddress` is omitted. See [deployment details](docs/DEPLOYMENT_AND_SECURITY.md).

## Check receipts by payment method

Open **Conferência de pagamentos** and select the licensing year in the sidebar. Totals group actual incoming payments into **Numerário**, **Transferência**, **MB WAY** and **Outro**, showing receipts, refunds, net amounts and movement counts. License payments include the licensing/club/shipping amounts actually received; standalone quota payments are included separately within each method. Canceled processes remain included because cancellation does not refund money. Deleted process movements are absent, as in other current-ledger reports. Outgoing federation payments, starting cash float and other expenses are excluded.

Use **Só hoje**, **Toda a época**, or an inclusive payment-date range to check a renewal day or another period. The year refers to the license/quota season, so 2027 receipts paid during December 2026 are included. Enter each amount counted/verified under **Conferido (€)**; the difference is counted minus the recorded net amount. Blank fields are unverified and zero is a valid count. Counts stay only in the open page's memory, scoped to the year and period; a browser reload clears them. **Atualizar totais** fetches the latest ledger while retaining those counts. The displayed consultation time identifies the data snapshot.

Export **resumo CSV** to save method totals, entered counts and differences, or **movimentos CSV** for the underlying transactions with Portuguese dates. This is a read-only reconciliation aid: counts do not edit payments or create saved reconciliation sessions. Both browsers can consult the same ledger and refresh to include the other operator's new entries.

If a payment was assigned to the wrong method, choose **Corrigir método** beside it in the process payment history, the quota-only payment history, or **Conferência de pagamentos → Ver os movimentos incluídos**. Choose **Numerário**, **Transferência**, **MB WAY** or **Outro**, then **Guardar correção**. This changes only the method of that exact payment/refund; its amount, date and reference stay unchanged. It works for canceled/submitted processes without changing forms, balances or federation obligations. The before/after methods are audited, and stale corrections are rejected if another operator changed that method in the meantime. Reports update after saving; previously exported CSV files remain historical copies.

## Configure a club or start another club

Choose **Época de licenciamento** in the sidebar and click **Ver ano** (or press Enter). The selected year updates the license navigation label, dashboard, process list, federation batch list and license CSV export. It is remembered in that browser. New processes use this year and its reviewed forms/fees; previous processes retain their original year, revision and prices. Gift and archive screens initially follow the selected year and also have their own year controls.

You can view any year from 2000 to 2100. Preparing a new license requires a validated form/fee package for that year. Unsupported years show a clear notice and cannot silently reuse another year's official PDFs. The supplied real package is currently FPVL 2027; see [the form-library guide](forms/README.md) to add another year.

Open **Importação e definições → Configuração do clube**. Set the official and short club names, medical-form short name, address, NIF, contact details, school license, pilot/student club fees, default discipline and instructor details. Defaults are proposed in new applications and can be adjusted per process. Existing processes keep their snapshots until explicitly saved again, and submitted processes remain frozen.

Set the default home-delivery shipping price alongside the annual club fees. In a pilot's preparation, opt into **envio do cartão para casa** and adjust the shipping amount for that process, including zero for free shipping. Without that option, shipping costs are zero. The associate pays licensing + club fee + optional shipping; FPVL batch totals include **only federation licensing topics**, excluding both the club fee and shipping. [Process charges and shipping](docs/PROCESS_CHARGES.md) explains defaults, snapshots and exports.

Choose the main logo, header logo, emblem and accent colour. Upload PNG/JPEG logos up to 5 MB for a different club, or use a text name without images. Uploaded logos are stored alongside that club's database and included in full backups. No club names or artwork are bundled; upload branding for each private installation.

For another club, start a separate database directory. For example:

```powershell
.\Start-ClubManager.ps1 -Database data/another-club/club.sqlite3 -Port 8766
```

New databases start with a blank club profile, no logos, no associates and no chosen import workbook. Club identity and records are configured per installation. Each database directory holds its own attachments and branding. This is one club per local instance, not a shared multi-club hosted service.

Place that club's Excel file in the project folder, select it under **Excel deste clube**, and save before previewing/importing. The current importer expects the validated `PILOTOS` sheet layout; arbitrary column mapping is not implemented. New clubs can also add associates manually. Generic club settings do not make the FPVL licensing forms applicable to other federations or years.

The launcher uses the bundled Codex Python runtime when available. For a separate Python 3.11+ installation:

```powershell
python -m pip install -r requirements.txt
python -m app.server
```

## First use

1. New club databases start empty. Import a local workbook or add associates manually. Review associates under **Associados**, especially nationality, sex, missing NIFs and outdated identification details. Member number, membership status and profile are editable club fields and were not inferred from legacy formulas.
2. Under **Importação e definições**, confirm the club name and short name used on the medical form. Enter the school's name and operating license information for LA applications.
3. Choose **Novo processo** and follow the four steps: explicitly select the associate who is renewing, confirm personal data, choose LP/LA options and club fee, then review the itemized total. Other associates receive no annual application automatically. Corrections to personal data are saved back to the associate when the wizard finishes.
   In **Modalidades**, select one or more checkboxes. All selections are saved with the process and filled into its PDF. Club configuration can propose several default modalities; older single-modality records remain compatible.
4. Choose **Guardar e gerar ficha** to save and download the completed license PDF. The medical PDF can be generated from the process. Review the PDFs before using them. The PDFs remain editable. Signatures, medical declarations and physician decisions are left blank. Photos are not embedded.
5. Record incoming payments, including their date, method and receipt reference. Partial payments and negative refund entries are supported.
6. Under **Digitalizações finais e comprovativos**, attach the final signed and stamped license form, medical certificate, photo, guardian authorization or payment evidence. PDF, JPEG and PNG are accepted up to 20 MB each. Uploads are stored per process and never overwrite previous uploads. Selecting the signed/stamped category confirms receipt; signatures are not electronically verified. Enter the medical certificate issue/exam date; validity defaults to six calendar months later and remains editable to match the certificate. The Mod.06 template has not been supplied.
7. Select ready processes in **Licenças** and create a submission batch after actually sending the documents to FPVL. Sending is recorded manually; the application does not email or upload documents.
8. Under **Envios à FPVL**, record payments already made to the federation. Federation amounts exclude the club fee and are separate from incoming pilot payments.
9. Open submitted processes to record card arrival, delivery date and the person who collected the card.

Open an ongoing process and choose **Cancelar processo**, then enter the reason. Its documents and payment history remain available under **Cancelados**, and **Reabrir processo** resumes the same record. Cancellation excludes it from active dashboard totals, actionable filters, new batches and prior-year reference choices. It prevents new positive payments, document uploads, PDF generation and card changes until reopened; refunds already made can still be recorded as negative payments. A submitted cancellation preserves its batch and federation amounts: handle withdrawal and financial corrections with the federation separately. Completed processes with cards delivered cannot be cancelled. Cancellation and reopening are recorded in the audit history and included in annual exports.

To replace a preparation made with an older form, cancel it, open it under **Licenças → Cancelados**, then choose **Eliminar processo**. This option is available only before federation submission. Confirming permanently removes that process, its payment entries and attached files, then opens a new preparation for the same associate/year using the current forms. Payments are neither refunded nor transferred automatically; review them before confirming. The associate, standalone quota payments, gift history and audit trail remain. Deleted process IDs are not reused. If a scan cannot be removed from disk, a cleanup warning and audit event identify the remaining work. Sent processes cannot be deleted because their federation history must remain intact.

Dialog close controls are an accessible **×**. Action buttons use green for new records/processes, blue for editing, red for process cancellation and neutral colors for close/download/navigation. Ordinary save actions retain the club accent color.

## Source handling

- Select a local `.xlsx` or `.xlsm` file using the supported `PILOTOS` layout: header row 2, named records from row 3. Macros are never executed. The source is never overwritten.
- Personal data from columns A:R and qualifications from T:Z are mapped in `app/importer.py`. Column S is labelled for deletion and is excluded. Membership formulas in AA and legacy selection/total columns AB:BB are excluded.
- Source error values and formulas with broken references are reported, not repaired or used to infer applications or payments.
- The mapped source columns contain no nationality or sex values. Missing data stays blank on source import and can be completed individually.
- Re-import uses source filename, sheet and row as provenance. It skips rows already imported and never overwrites edited records. Do not reorder the source between imports. General Excel column mapping and changed-source reconciliation are future work.
- The source file is checked again before an import is committed.

## PDF templates

The active package is `fpvl/2027/v2`, using the updated pilot form under `forms/fpvl/2027/v2/`. It adds optional instructor-license activation (€100), maps the renamed IPPI checkbox and uses the updated passenger bi-place insurance label (€60). The archived LP/LA originals remain under `forms/fpvl/2027/v1/`; V2 reuses the unchanged student form and the medical edition under `forms/ipdj/2022-12/v1/`. New processes use V2; existing saved processes keep their original form, prices and signed-document revisions. Restart the server and refresh the browser after updating the library. [forms/README.md](forms/README.md) describes the structure and annual update procedure. Each revision carries its field mapping, fee catalog, metadata and checksums. `app/catalog.py` validates options against the selected package. An LP first issue at zero cost is the specific option printed on the form for applicants with a valid LA; confirm that condition manually.

The LP template has disconnected duplicate field objects. Generated copies bind each exact visible field to its canonical form entry. The LA template incorrectly lists document types in its sex dropdown; generated copies correct that list. The originals are preserved. Generated PDF values are reopened and verified against the requested values.

Each process stores personal data, organization details and fees as a snapshot, plus its form-package ID and fingerprint. Saving a draft refreshes its personal/club snapshot without changing its form revision. Submitted preparation snapshots are frozen. Archived packages remain available after a new year/revision is activated. New annual templates and mappings must be validated before use.

If an associate was corrected after preparing a process, its details identify the changed fields. Choose **Atualizar dados para a ficha** to refresh an active unsubmitted draft and its checklist, then regenerate the PDF. Existing signed scans become previous revisions if the PDF data changes. Submitted forms retain their original personal data.

An uploaded signed form only satisfies the current preparation when its revision matches. If preparation data changes after signing, the detail page explains that the earlier scan remains archived and a signed copy of the current form is needed. A medical scan is acknowledged as uploaded, while its exam date and validity still require manual confirmation; **Completar dados do atestado** opens those fields. Photographs are optional and do not prevent sending pilot or student processes to the federation.

Entering a medical certificate's issue/exam date proposes an expiry six calendar months later. The target date uses the last available day when necessary (for example, 31 August → 28/29 February). You can override the expiry to match the certificate. Saved expiry dates are retained; **Calcular seis meses** explicitly reapplies the default. Without an issue date, no expiry is invented. The same default applies on save when an issue date is supplied with blank validity.

Before sending an LP/LA process to FPVL, upload the **final signed medical exam** under **Exame médico final assinado (obrigatório para envio)**. Recording its dates alone is insufficient. The submission checks that this attachment exists and its stored file is unchanged. Draft preparation can be saved before upload. Quota-only renewals require no medical exam, and photos remain optional.

**Guardar e gerar ficha** saves the preparation but generates the license PDF only when its mandatory personal fields, renewal license number and applicable club/school/instructor details are complete. Otherwise, the saved process opens with the missing fields listed. Direct license PDF downloads enforce the same check. Payment and returned signed documents are checked at federation submission and do not prevent generating the form for signature. The separate medical questionnaire can still be prepared for the doctor to complete.

New final signed license forms and medical exams are saved under `data/attachments` with readable filenames such as `12345_form_2027_<unique-id>.pdf` and `12345_exam_2027_<unique-id>.pdf`. When the license number is unavailable, the pilot's name is used instead. The year and unique ID distinguish processes and repeated uploads. Existing attachments keep their current filenames; the original upload name is also retained.

## Annual gifts

To renew only club membership, choose **Novo processo → Renovar só quota do clube**, or use **Quotas do clube**. Select the associate/year and record the annual fee payment. This skips LP/LA choices, medical/document checks, PDF generation, card shipping and federation steps. The default amount uses the annual pilot/club-only fee in club settings and can be adjusted before the first payment. The quota screen shows standalone payments, refunds, balances and a CSV export for the selected year. Reaching the annual fee makes the associate eligible for the club gift without creating a license process. See [quota-only renewals](docs/PROCESS_CHARGES.md#quota-only-renewals).

The annual present is offered **by the club to associates who have paid at least the positive annual club fee**. Registration alone does not qualify an associate. Reaching the club-fee amount is enough even if federation licensing charges remain outstanding. The default **Ofertas do clube** list and pending counts include only eligible associates.

Record gift delivery separately, identifying the present/variant, date and associate or representative who received it. There is one gift per associate/year, shared across LP/LA processes. Payment does not mark delivery automatically. Refunds and process cancellations recalculate eligibility; older deliveries remain visible under **Entregas a rever**.

For fee-paying associates without a license process, choose **Quota por confirmar → Quota anual** and record the separate club-fee payment. Do not duplicate money already recorded in a license process. Standalone quota payments and eligibility evidence are included in annual exports and full backups, and are never rolled forward by annual base import. See [the club gifts guide](docs/CLUB_GIFTS.md) for rules, thresholds, corrections and exports.

## Storage and backups

Use **Arquivo anual** to download a season ZIP with Excel-readable CSV reports, exact JSON records, scans, form templates and a reusable `renewal-base.json`. Preview and import that base to reuse people and prior choices without bringing old payment or delivery states into new renewals. Existing personal-data corrections are preserved. [Annual archive instructions](docs/ANNUAL_ARCHIVES.md) explain the files and next-season workflow. CSV reports can be viewed in Excel; edited CSV/XLSX files are not round-trip inputs.

A default installation uses `data/club.sqlite3`. Optional private `data/instance.json` configuration can select a database with `{"database":"data/my-club/club.sqlite3"}`; an explicit `--database` / `-Database` argument takes precedence. Custom `-Database` paths keep each club's scans in an adjacent `attachments` folder and uploaded logos in an adjacent `branding` folder. Use **Descarregar base de dados** for a ZIP backup containing the database, change history, attachments, uploaded branding and versioned forms library. Keep the source Excel separately in a protected location.

To restore: stop the relevant server and move its current database directory aside as a preserved copy. Extract the backup's `data` contents into the directory for that club and start it explicitly using `-Database path/to/club.sqlite3`. Preserve the current forms library separately, then restore the backup's `forms` folder alongside the application so its archived packages and registry match the restored processes. Backups use the canonical filename `club.sqlite3`; restore into the intended database directory and select it explicitly. CSV exports are summaries, not full backups.

## Scope and validation

This is a prototype with one database host. It defaults to loopback, with optional private-IPv4 LAN binding and a session request token. It has no administrator accounts, automatic cross-browser refresh, automated federation delivery, electronic signatures, or email reminders. Uploaded medical scans are retained exactly as supplied; the app does not extract or infer clinical answers. Authenticated deployment and robust shared-workflow controls remain future work.

Run the meaningful workflow and PDF checks with:

```powershell
python -m unittest discover -s tests -v
node --check web/app.js
node --check web/renewal.js
node --check web/club.js
node --check web/gifts.js
node --check web/annual.js
node --check web/seasons.js
node tests/test_seasons.js
node tests/test_quotas.js
node tests/test_medical_dates.js
node tests/test_dates.js
node tests/test_deletion.js
node tests/test_payments.js
```

Tests use synthetic people and temporary databases. They cover fee selections, partial payments and refunds, independent document requirements, batch submission, frozen snapshots, card ordering, federation reconciliation, import idempotency, scan validation and storage, multipart uploads, full backups, and the real PDF templates. The generated LP, LA and two-page medical PDF samples have been visually checked. Browser checks cover the dashboard, workbook import, student renewal pricing, the four-step wizard, PDF generation, attachment upload and payment reconciliation. Browser test data is isolated from real club data.
