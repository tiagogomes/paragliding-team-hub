# Gifts from the club to fee-paying associates

The annual gift is a present **from the club to the associate**. It is not a donation from an associate. Registered membership alone does not confer entitlement: the associate must have paid at least the applicable positive annual club fee for that season.

Reaching the club-fee amount is sufficient, even when federation licensing charges remain outstanding. This is a gift-eligibility threshold; it does not change how license balances or federation transfers are calculated.

## Eligibility and delivery

- For an active LP/LA process in the selected year, net recorded incoming payments (payments minus refunds) must reach that process's positive club-fee amount. Full license payment is not required. Cancelled processes and zero club-fee processes do not establish eligibility.
- Associates without a license process can pay their annual club fee separately. In **Ofertas do clube**, choose **Quota por confirmar**, find the associate, and choose **Quota anual**. Record the applicable positive fee, amount, date, method and reference. Partial payments and negative refunds are supported. The initial annual fee remains fixed for that person's standalone ledger that year; later entries use the same fee. Standalone refunds cannot exceed its net recorded payments.
- Standalone fee entries are for separate payments only. Do not duplicate a payment already recorded in a license process. Eligibility is satisfied by a qualifying process or the standalone fee ledger; incomplete amounts across distinct ledgers/processes are not combined.
- Payment eligibility never marks a present as delivered. Record the item/variant, delivery date, and associate or representative who received the gift from the club.
- One gift record exists per person/year, shared across any LP and LA processes. It does not create a license process or settle any license balance.
- Pending, delivered and declined gift states require current payment eligibility on the server. `not_applicable` can record an exception for an ineligible associate. Delivery also requires a date and recipient.

The default list and pending counts contain only eligible associates. Use the eligibility filter to review unpaid/unconfirmed associates or all records. If a refund or cancellation removes eligibility after delivery, the delivery record is preserved and flagged under **Entregas a rever**. This also exposes older gifts created before the eligibility rule was enforced. No existing gifts or payment entries are silently rewritten.

## Storage, exports and next year

Standalone payments are immutable movements in `club_fee_payments` with integer-cent fee/payment amounts and audit records. `Store.gift_eligibility` derives evidence from current process payments and standalone fee movements; the API state includes eligibility evidence. Gift delivery remains in `gifts`.

The annual ZIP includes `quotas-sem-licenca.csv`, `elegibilidade-ofertas.csv`, and the same data in `year-data.json`. The gift-list CSV exports the current filters and explicitly labels the club as giver and associate as recipient. Full database backups include the ledger. Annual base import carries no fee payments, eligibility or gift delivery into a later year.

## Personal-data snapshots and stale gender warnings

A license process keeps the personal data used to prepare its PDF. Editing the associate later can leave the process snapshot behind, including its sex field. The detail page now identifies differences and offers **Atualizar dados para a ficha** for active, unsubmitted drafts. The action refreshes the snapshot through normal preparation validation, updates the checklist and increments the process version. If PDF values change after a signed scan, that scan remains archived and the current signed-form flag is cleared. Regenerate and review the PDF after updating. Submitted snapshots are preserved; cancelled processes must first be reopened.
