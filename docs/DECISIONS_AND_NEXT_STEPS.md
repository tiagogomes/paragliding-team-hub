# Decisions and next steps

Updated: 2026-11-29.

## Implemented decisions

| Decision | Reason / consequence |
| --- | --- |
| Separate associates from annual applications | Associates do not necessarily renew every year; preserve history |
| Explicit associate selection and guided preparation | Avoid creating annual licenses for the whole register |
| Integer cents and separate incoming/outgoing ledgers | Reconcile associate payments and federation payments without mixing club fees |
| Snapshot personal/organization/fee data | Preserve what a specific application was prepared/submitted with |
| Preserve original Excel/PDF sources | Macros, broken formulas and template defects must not damage the originals |
| Fill interactive PDFs and verify read-back | A visible field appearance alone can hide missing canonical field values |
| Keep generated forms and signed scans separately | Signatures and club stamps arrive after preparation |
| Version signed preparation documents | Earlier scans remain available when application data changes |
| Club gifts per eligible associate/year | The club gives the present after net payment reaches a positive annual club fee; full license settlement is not required. Delivery remains separately confirmed, with one gift across LP/LA. Standalone fees support non-renewing associates. |
| One club per database/instance | Reuse club configuration without sharing another club's records |
| Generic profiles with private branding | Each installation provides its own identity and uploaded artwork; new profiles start empty |
| Local-only prototype initially | Authentication and shared hosting are not yet implemented |
| Versioned form packages by federation/year/revision | Keep original PDFs, filling maps and fees together; pin existing processes to their original package |
| Medical form versioned separately by issuer/edition | Reuse the unchanged medical edition across license seasons explicitly |

## Proposed collaboration workflow

A renewal-day workflow can have one operator preparing renewals and another recording payments. Both need the same data. A private local-network deployment is one possible approach. A shared backend, user authentication and safe cross-browser updates are required; they are not complete in the current prototype.

## Recommended implementation sequence (proposed)

1. Confirm the first target: same-venue private local network, private remote access, or hosted service. Recommendation: local network for the first two-person renewal day.
2. Introduce an established authentication/session framework and named accounts. Agree the renewals/finance/admin permissions.
3. Adapt APIs to enforce permissions and limit sensitive data returned to each role. Attribute audit events to users.
4. Add list/balance refresh, stale-edit handling, payment idempotency and transactional concurrency tests.
5. Configure a production-capable server and HTTPS for the chosen environment. Keep one local database/scan store initially if suitable.
6. Add scheduled backups, restore drills and startup/restart procedures for the host.
7. Rehearse the whole day using fictitious people and two separate devices before real use.

This sequence is a planning recommendation. Select the deployment environment and access policies before implementing shared access.

## Questions still open

- Will both operators always be at the same venue/network, or do they need routine remote access?
- Which device can reliably host the club's data and stay awake throughout the event?
- Should the finance user be able to edit fees, issue refunds and see federation payment details, or only record incoming payments?
- Who needs access to medical scans, identity records, exports and full backups?
- Who manages accounts, recovery, backups and software updates?
- Where should protected backups be kept, and what retention rules does the club choose?
- Does future club reuse mean separate installations, or eventually one hosted service with tenant isolation? Current implementation is separate installations only.

## Functional follow-up beyond the first shared release

- Future-year templates and fee catalogs, with explicit versioning/validation.
- General Excel import mapping and source reconciliation instead of row-provenance-only skipping.
- Mod.06 template if provided.
- Optional photo embedding and batch document packaging if requested.
- Optional pilot self-service, reminders or federation integration if requested.

No public hosting, authentication, background synchronization, scheduled backups, multi-tenancy or automated federation sending should be described as delivered until implemented and tested.
