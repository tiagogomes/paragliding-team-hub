# Deployment, authentication and collaboration

Assessment date: 2026-11-29.

## Current readiness

The prototype is not ready for public online deployment or shared operational use. It currently supports one local installation with no user accounts. Authentication and collaboration changes described below are proposed, not implemented.

The standard-library server is a development/prototype choice. Python explicitly states that `http.server` is not recommended for production and implements only basic security checks. [Python documentation](https://docs.python.org/3.12/library/http.server.html)

The embedded page token is request protection, not authentication. There is no login, logout, user identity, account disabling, role enforcement or user-attributed audit trail. Current browsers also do not refresh after another operator's changes. Simply changing the listening address or adding a public tunnel would not deliver the required protection or shared workflow.

## Recommended first deployment

For two people at the same renewal venue, prefer a private local-network deployment after completing authentication and collaboration work:

```text
Renewals browser ──┐
                  ├── local HTTPS application server ── local SQLite database
Payments browser ─┘                                   └─ private scan/logo folders
```

One club laptop or small computer hosts the application, database and documents. Both operators connect through their own browsers and accounts on the same private network. No public internet hosting is required for ordinary use at the venue. The host must remain powered on, awake and connected. A working local network is still required; some guest Wi-Fi configurations isolate clients and would need a suitable separate private network.

Keep the database on the application host. Browsers should communicate with the application, not open a shared SQLite file. Do not use a shared-drive or synchronized-folder database as a substitute for an application server. SQLite's documentation distinguishes this network-filesystem pattern from using SQLite locally behind an application server. [SQLite network guidance](https://www.sqlite.org/useovernet.html), [appropriate uses](https://www.sqlite.org/whentouse.html)

For two operators and modest writes, retaining SQLite on the host is a reasonable starting design, subject to transaction/concurrency tests. It does not automatically require PostgreSQL. A larger hosted deployment or multiple application instances would justify reassessing that choice.

## Alternatives

| Option | Suitable use | Main tradeoff |
| --- | --- | --- |
| Private local network | Two administrators together on renewal day | No public hosting; host and local network must remain available |
| Private remote network/VPN | Administrators need access from different places | Internet and private-network setup required; app authentication still needed |
| Authenticated hosted application | Regular remote access without a club laptop as host | Hosting, storage, monitoring, backups and ongoing maintenance required |

Authentication and collaboration implementation are pending. Each deployment needs explicit decisions about host hardware, network access, certificates, account permissions, storage and operating costs.

## Authentication and authorization

Use separate named accounts for the two operators. A shared password would not establish who recorded or corrected a payment. Use an established framework's authentication/session facilities instead of expanding the current page-token mechanism into a custom login system.

Suggested roles, pending the club's confirmation:

- Administrator: profile, user management, imports, full backups and permission management.
- Renewals operator: associate checks, annual choices, PDF preparation, required document receipt, federation and card workflow; access to relevant payment status.
- Finance operator: associate identification needed to match payments, amount due, payment/refund recording and financial reconciliation. Medical scan access should not be granted merely to take a payment.

Roles must be enforced on the server, including API responses, scan downloads, backups and exports. Hiding buttons is insufficient. The current all-data `/api/state` response needs to be filtered or split so a restricted account cannot retrieve unrelated identity or clinical material.

Sessions need a proper login/logout lifecycle, session rotation, expiration, server-side invalidation and secure cookies over HTTPS. Preserve CSRF protection. Add login throttling and a practical account-recovery procedure. MFA is appropriate for public/remote administrator access; its exact mechanism is still a design choice. OWASP distinguishes user authentication from authorization and recommends default-deny authorization. [OWASP session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [OWASP authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

## Shared renewal-day behavior

Both browsers must use one authoritative server/database. Start with periodic refresh of lists/balances and refresh on tab focus; consider server events if needed later. Do not replace a partially completed form while an operator is typing. Show a last-updated indication and a clear notice when viewed data has changed.

The renewal desk should be able to prepare a process and immediately see payment status. The finance desk should see a newly created process, its itemized amount and outstanding balance without reloading the whole application manually.

Before operational use:

1. Extend version checks to all mutable entities that need stale-edit protection, including associate details and card events. Check conflicts atomically within transactions.
2. Add idempotency identifiers for payment/refund, submission and upload requests so retries or double submission do not create duplicate financial/document records.
3. Keep preparation edits separate from payment events so a payment does not overwrite a renewal draft and a draft does not overwrite payments.
4. Attribute changes to the authenticated account. Minimize sensitive data in audit events and application logs.
5. Test simultaneous edits, connection loss, stale forms, repeated clicks, refunds, uploads during payments and host restart with two independent browser sessions.

## Minimum release work

- Replace the prototype HTTP serving layer with a supported application framework/production server, with safe exception handling and bounded requests.
- Add authentication, authorization, session management and role-filtered data access.
- Configure HTTPS for the chosen local/private/hosted environment, without relying on users bypassing certificate warnings.
- Add explicit deployment host configuration and allowed-host/origin checks. Do not expose the current server by merely widening its bind address.
- Keep database, scans, uploaded branding, source workbook and backups outside any publicly served directory. Review which branding assets may be public.
- Restrict document/backup/export access by role. Validate allowed file content and size; assess PDF sanitization/malware scanning for the selected deployment.
- Configure scheduled backups for database, scans and branding, plus recovery tests. Protect backup access and encryption appropriate to the devices/storage used.
- Establish retention and deletion rules for identity and medical documents with the club. No retention period has been invented or implemented.
- Add dependency/runtime maintenance, startup/restart behavior, health checks and useful non-sensitive operational logs.
- Complete two-user workflow tests and a focused security review before release.

Framework selection, certificates, credentials, deployment destination and access permissions remain future implementation decisions. A framework with built-in accounts, groups, sessions and migrations is preferable to hand-writing all these facilities, but no migration has been implemented or committed as a product decision.
