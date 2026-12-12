# Project knowledge

Updated: 2026-11-29 (Europe/Lisbon).

These files describe product requirements, implementation, limitations and proposed deployment options. Club identity, artwork, associate records and installation-specific administration are private configuration and are excluded from the repository.

- [Requirements and workflow](REQUIREMENTS.md): product scope and business rules.
- [Architecture and data](ARCHITECTURE.md): implemented components, storage and PDF/import details.
- [Deployment and security](DEPLOYMENT_AND_SECURITY.md): current readiness, local-network recommendation, authentication and collaboration work.
- [Decisions and next steps](DECISIONS_AND_NEXT_STEPS.md): implementation decisions, open questions and proposed delivery sequence.
- [Handoff](HANDOFF.md): concise context for the next development session.
- [Versioned forms library](../forms/README.md): original PDFs, annual mappings/catalogs and revision workflow.
- [Annual archives](ANNUAL_ARCHIVES.md): season ZIP, Excel-readable reports and reusable JSON base.
- [Club gifts and quota eligibility](CLUB_GIFTS.md): club-to-associate gifts, partial-payment thresholds, standalone annual fees, delivery review and stale personal-data snapshots.
- [Process charges and shipping](PROCESS_CHARGES.md): federation/club/postage split, optional home delivery and per-process shipping overrides.

The root [README](../README.md) remains the operating guide for the current local prototype. A proposed feature in these notes is not an implemented capability. The latest regression suite passed 87 Python tests plus the JavaScript Portuguese-date, medical-date, year-selection and quota-summary , canceled-process deletion and payment reconciliation/method-correction checks. Coverage includes LP V2 checkbox/widget round-trips and archived-revision preservation, mandatory final medical-exam uploads, optional home-delivery shipping and federation charge separation, optional-photo submission, versioned document receipt, year-specific packages and exports, gift eligibility, standalone club fees, personal-data snapshots and legacy-date import review; this is not a production-security or two-user concurrency assessment.

