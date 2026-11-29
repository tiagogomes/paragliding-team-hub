# Process charges and optional card shipping

Each license process separates three amounts:

| Amount | Purpose | Included in the FPVL batch total? |
| --- | --- | --- |
| Federation licensing topics | Issue/renewal, insurance and selected federation options | Yes |
| Annual club fee | Associate's club membership fee | No |
| Optional shipping | Posting the license card to the associate's home | No |

The amount collected from the associate is the sum of these three components. The federation receives only its licensing amount. A federation batch and its outstanding balance exclude both club fees and shipping. Incoming associate payments and actual outgoing federation payments remain separate ledgers.

## Configure the default

In **Importação e definições → Configuração do clube**, set **Portes predefinidos para envio do cartão para casa (€)**. The value must be non-negative and have at most two decimal places. A new installation starts at zero. Saving this default does not change the charges of existing processes.

## Choose shipping for an individual pilot

In step 3 of license preparation, select **O piloto pretende receber o cartão em casa**. The shipping input proposes the club default and can be changed for that pilot's process. A value of zero allows free home delivery. If home delivery is not selected, no shipping charge is added, regardless of the club default.

The final review and process detail show the federation amount, club fee, shipping and total payable separately. Home delivery uses the associate's address saved with that preparation; review the address before completing the process. Shipping charges apply to this annual process and are not a permanent associate-level price override.

Changes can be made while preparation is unsubmitted. Submitted fee snapshots remain frozen, like the club fee and licensing topics. A shipping-only change does not invalidate a signed license scan when the official PDF fields remain unchanged. Posting, purchasing postage and confirming physical delivery are manual club activities; selecting home delivery does not perform them automatically.

## Quota-only renewals

Choose **Novo processo → Renovar só quota do clube** or open **Quotas do clube**. The workflow asks only for an associate, year, annual fee and payment details. There is no license process, modality, medical examination, signed license form, photo, PDF, shipping or federation submission. This option remains available for years without reviewed license templates.

The proposed fee uses the annual pilot/club-only default in club settings. Adjust it before the first standalone payment; subsequent movements use that person's recorded annual fee. A quota renewal appears in the list after its first payment. Partial payments and negative refunds are supported, with the net paid amount and outstanding balance displayed. A positive annual fee paid in full establishes gift eligibility; delivery of the present remains a separate confirmation.

The list groups standalone movements once per associate/year, including prior entries made through the gift screen. It provides a year-filtered CSV export. Payments already included in a license process must not be registered again here. Standalone quotas are separate from license totals and do not create federation obligations. Their movements are preserved in annual archives and full backups, but annual base import does not roll payment or delivery status forward.

## History, exports and annual reuse

Older processes default to club collection with zero shipping and retain their original charges. New charges carry explicit recipient categories; older snapshots are classified by their original charge IDs without rewriting historical records.

License CSV reports and annual JSON/CSV exports include shipping selection, shipping amount and the federation/club/shipping split. Full backups preserve those records. Annual base import reuses associates and license topic/modality choices; it does not copy shipping requests, prices, payments or delivery confirmation into a new process. Review each new season's delivery choice and current defaults.
