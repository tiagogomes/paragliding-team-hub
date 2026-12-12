# Requirements and workflow

Updated: 2026-11-29.

## Purpose

Manage a Portuguese paragliding club's associates and selectively prepare annual pilot/student licensing applications. Reuse permanent associate data while recording each year's choices, fees, documents, payments, federation submissions, card deliveries and gifts.

## Product requirements

1. Import the existing Excel associate register without running its macros or changing its original contents.
2. Keep all associates in the register. Not every associate renews a license every year. Create a license process only for an explicitly selected person, year and license type.
3. Guide the administrator through selecting the associate, checking personal data, choosing issue/renewal topics and club fee, reviewing the total and generating the filled PDF.
4. Support LP (pilot), LA (student) and identification prefill for the sports medical examination form.
5. Calculate the amount the associate owes from the selected federation topics plus the club fee. Keep amounts and payment history attached to that annual process.
6. Attach the final scanned documents containing real signatures and club stamps. The generated draft and returned signed scan are separate artifacts.
7. Track incoming payments, federation submissions, outgoing federation payments, license-card arrival and delivery to the pilot.
8. Track gifts offered by the club to associates who paid at least the positive annual club fee, including the present, delivery date and associate/representative who received it. Registration alone is insufficient; reaching the club fee qualifies even while federation fees remain outstanding.
9. Configure club identity, logos, theme and operational defaults privately for each installation. No specific club branding is bundled.
10. Support two people working during renewal day: one processing renewals and another tracking payments. Both need to see the same shared data. This shared workflow is proposed and is not yet delivered.
11. Preserve project knowledge in Markdown files.

## Implemented renewal workflow

**Novo processo** offers license preparation or **Só quota do clube**. Club-only renewal collects the associate, year, annual fee and payment, and skips all license/document/form/federation/card-shipping steps. Standalone quotas are visible under **Quotas do clube**, with partial payment/refund history, balances, CSV export and gift eligibility. They work without an LP/LA process or matching-year license package.

Select the licensing year from the sidebar before preparing processes. The navigation, dashboard, licenses, CSV export and batch list follow that year. It is remembered per browser; the initial default is the active form package year. Different years can be viewed independently, and new processes use the matching validated package. An unavailable year's official templates/fees must be added and reviewed before license preparation. Existing processes keep their year/package snapshots.

1. Select one associate, LP/LA and discipline for the supported 2027 template set.
2. Confirm or correct the associate's personal information. On successful completion, corrections update the associate register and the process snapshot in one database transaction.
3. Select exactly one main issue/renewal option and any supported optional topics. Enter or accept the configurable club fee.
4. Review the itemized total, save the process and download the completed editable PDF for review.
5. Obtain the actual signatures and club stamps, then upload the returned scan. No signatures, stamps, clinical declarations or physician decisions are fabricated by the app.
6. Complete document checks and incoming payments. Enter the medical certificate issue/exam date, review the six-calendar-month expiry default and adjust it to match the certificate if necessary. For minors, record the guardian/Mod.06 requirement.
7. After actually sending the documents, record a federation batch containing ready processes. The app does not send documents to FPVL.
8. Record payments already made to the federation separately from money collected from associates.
9. Record card receipt, delivery date and the collector's identity.

## Business invariants

- One application per associate/year/type. LP and LA may both exist for the same associate/year.
- One gift from the club per associate/year, shared across LP/LA processes. Eligibility requires net payment reaching a positive club fee in an active same-year process, or a separately recorded standalone annual-fee payment. Associates without license processes can qualify through standalone fees. See [CLUB_GIFTS.md](CLUB_GIFTS.md).
- Permanent personal data and annual application choices are separate.
- An application may select several modalities (Parapente, Paramotor, Asa Delta and Parakite). At least one is required. LP/LA PDFs tick every selected modality; medical identification lists the selection. Club defaults may also select several modalities.
- Federation prices come from the supplied 2027 forms. Club fees are configurable and editable per application.
- Application totals and balance are calculated in integer euro cents. Partial payments and negative refund/reversal entries are supported.
- Outgoing federation totals include only federation licensing topics and exclude both club membership fees and shipping. Associate totals include all three components, shown separately.
- Card shipping to the associate's home is optional per process. The club profile defines a non-negative default; the administrator can override it per pilot's process, including zero. No home-delivery selection means zero shipping. Existing/submitted snapshots are preserved, and annual base import does not roll shipping forward. See [PROCESS_CHARGES.md](PROCESS_CHARGES.md).
- Paid does not imply submitted, medically complete, card delivered or gift delivered.
- Existing applications preserve personal, organization and price snapshots. Saving a draft refreshes its snapshot; submitted preparation details are frozen.
- Changing PDF data after attaching a signed form marks that form as an earlier preparation revision and clears its current signed-form completion flag. Previous scans remain available.
- Uploading a signed/stamped category is the administrator's receipt confirmation, not cryptographic signature validation.
- A signed-license upload for the current preparation revision satisfies receipt even if a later draft save unchecks the manual receipt checkbox. Earlier signed revisions remain archived and explicitly require a signed copy of the current preparation after PDF data changes.
- A medical scan confirms its attachment; the issue/exam date is entered by the administrator. Blank validity defaults to six calendar months after that date, clamping to the last day of the target month. The expiry remains editable, existing expiry dates are preserved, and no issue date is inferred from a scan. The checklist distinguishes an uploaded scan needing dates from an absent medical record.
- LP and LA submission requires an uploaded final signed medical exam in the medical category, in addition to valid issue/expiry dates. Dates or receipt flags cannot replace the attachment. Submission verifies that the stored exam file is accessible and unchanged. This requirement does not apply to quota-only renewals.
- New final license-form and medical-exam attachments have readable disk filenames using the license number (or pilot name), `form` or `exam`, the process year and a unique suffix. Repeated uploads remain separate; existing attachments retain their stored names and original upload names remain available.
- Associate and process saves normalize valid ISO or day/month/year dates (slash, dash or dot separators) into ISO storage. Renewal validation includes identity-document dates inherited from the associate record. Invalid calendar dates show the field requiring correction and prevent partial saves; normalization must not invent new expiry dates or modify submitted history.
- Date entry and date displays use Portuguese `dd/mm/yyyy` consistently across browsers, including medical validity, personal details, payments, gifts, federation submissions and card deliveries. CSV date columns use this format; timestamp columns retain their time/zone. Database/API/JSON dates remain ISO. Validate real calendar dates and preserve automatic six-month medical expiry and manual overrides.
- Saving preparation is allowed with missing mandatory form data, but **Guardar e gerar ficha** must not generate the license PDF until all required personal fields, LP renewal license number, and applicable club/school/instructor fields are complete. Show the missing fields on the saved process. Direct license PDF requests enforce the same requirement. Payment, medical receipt/dates and returned signed documents remain separate submission checks; they do not block preparing the license form for signature. Medical questionnaire generation remains available for completion by the doctor.
- Photographs are optional supporting attachments and never block LP/LA submission to the federation. Their receipt may still be tracked.
- Gift states are pending, delivered, declined and not applicable. Pending/delivered/declined require current quota-payment eligibility; delivery also requires a date and recipient. Default lists and pending counts include eligible associates only. Refund/cancellation changes eligibility without erasing delivery history; exceptions appear for review. Changing a campaign preserves saved gift-item records.

## Club configuration

Current settings include official/short club names, medical-form short name, NIF, address, contacts, school information, pilot/student club fees, discipline, default instructor/license, logos/emblem, accent colour and chosen workbook filename.

New databases start empty with a generic profile and no associates, logos or selected workbook. Existing configured club settings are preserved on upgrade. The app is one club per database/instance, not a hosted multi-tenant service.

## Boundaries and outstanding product choices

Ongoing processes can be cancelled with a reason and reopened later. Cancellation preserves snapshots, scans, payments and any federation batch; submitted withdrawals and refunds require separate administrative handling. Cancelled processes are excluded from active work and prior-season choice suggestions, but remain in history and exports. Delivered-card processes are completed and cannot cancel. Dialog close controls use ×; create, edit and cancellation actions have distinct colors.

A cancelled process may be permanently deleted after explicit confirmation only if it has no federation submission or card history. Deletion frees the associate/year/kind slot so a new process can use the current form package. It removes process payment entries and attachments/files, without refunding or transferring funds; the confirmation states these consequences and counts. Keep the associate, standalone quota ledger, gift history and an audit record of deletion with the removed payment/document metadata. IDs must not be reused. Report filesystem cleanup failures separately rather than silently leaving scans. Submitted processes remain non-deletable. Deletion is an optional UI action, never an automatic migration of existing preparations.

Payment reconciliation groups actual license and standalone-quota receipts by Numerário, Transferência, MB WAY and Outro for the selected season, with optional inclusive paid-date filters. Show positive receipts, refund magnitudes, net totals and movement counts, including canceled-process transactions. Exclude outgoing federation transfers and deleted transactions. Do not infer settlement allocations between federation, club and shipping from partial payments; show license-ledger versus standalone-quota subtotals. Allow temporary counted/verified amounts by method and report counted minus net, with blank distinct from zero. Provide summary and detailed CSV exports, a refresh action and the data consultation time. Counts remain in page memory per year/period and never alter the ledger or create persistent closing records.

Administrators can correct the method of an individual license or standalone-quota payment/refund. The correction must preserve amount, paid date, reference, balances, signed forms, gifts and federation totals, including for canceled/submitted applications. Require an explicit payment source and ID to distinguish overlapping ledger IDs, validate the new method, reject stale expected methods atomically and audit before/after methods. Expose correction from payment histories and the reconciliation movement list, refreshing grouped totals after save. Outgoing federation payments have no method field and are outside this correction workflow.

Annual work can be saved to a season ZIP with Excel-readable CSV tables, exact JSON records, scans and form packages. Importing its reusable base adds missing associates and preserves existing corrections. Previous license selections can be explicitly applied to a new process using current prices; no payments, signatures, medical validity, submissions, card deliveries or gift deliveries are rolled forward. Associates remain individually selected for renewal. See [ANNUAL_ARCHIVES.md](ANNUAL_ARCHIVES.md).

- Licensing forms and fee catalog are currently FPVL 2027 only. Configuring another club does not support a different federation or future year's templates automatically.
- New 2027 processes use the validated LP V2 package, including optional €100 annual instructor-license activation and the updated €60 passenger bi-place insurance label. Existing processes retain their pinned revision and prices; LA and medical templates are unchanged. No instructor activation is selected automatically from associate qualifications.
- Importing another club currently requires the same validated PILOTOS layout. Arbitrary column mapping is not implemented.
- Photos can be stored as attachments but are not embedded in the generated license PDF.
- Mod.06 is tracked, but its template has not been supplied.
- Authentication, administrator roles and live cross-browser updates remain proposed work.
- Optional private-LAN access is implemented through an explicit host IPv4 launch parameter; local-only remains the default. Authentication is intentionally deferred for this mode. Operators restrict the Private-profile TCP firewall rule to the partner laptop's remote IP. All allowed clients have full access over HTTP; browsers require manual refresh. Account roles, HTTPS and comprehensive collaboration controls remain pending.
- Exact account permissions, access outside renewal day, backup destination and retention policy remain undecided.
