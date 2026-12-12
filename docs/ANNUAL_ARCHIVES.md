# Annual archive and reuse

In **Arquivo anual**, choose the season and download its ZIP. You can export as often as needed; the application keeps the live records and creates no new processes when exporting.

The archive contains:

- `associados.csv`: all current associates, personal details and stable IDs.
- `processos.csv`, `topicos-e-quota.csv`, `pagamentos.csv`: selected-year processes, itemized charges, club fees and incoming payments/refunds.
- Process and itemized charge reports also include optional home delivery/postage and separate federation, club and shipping amounts. Neither club fees nor postage contribute to federation obligations. Shipping is preserved in annual records but is not rolled forward through base import.
- `lotes.csv`, `pagamentos-federacao.csv`: batches connected to those processes and their federation payments. A batch can span years; its totals describe the whole batch.
- `ofertas.csv`: that year's saved gifts from the club to associates.
- `quotas-sem-licenca.csv`, `elegibilidade-ofertas.csv`: standalone annual-fee movements and current gift eligibility evidence. Only net payment reaching the positive annual fee establishes eligibility; gift delivery is recorded separately.
- `documentos.csv` and `documentos/`: scan metadata and the original uploaded files, including older preparation revisions. Hashes are checked during export.
- `year-data.json`: exact structured annual records, including process snapshots and document links.
- `renewal-base.json`: personal data and that year's selected license topics/modalities for reuse.
- `forms/`, uploaded `branding/`, and `LEIA-ME.txt`: form library, uploaded club artwork and file instructions.

CSV files are human-readable UTF-8 with BOM and semicolon separators. Open them in Excel, or use Excel's text/CSV import and select UTF-8 and semicolon. Import identity numbers and postal codes as **text** to retain leading zeros. Money columns ending in `_cents` are integer euro cents. Formula-like text is prefixed with an apostrophe in CSV to prevent execution; JSON preserves the original text. These are reports: edited CSV files are not imported back into the app. Native XLSX editing/round-trip import is not implemented.

## Start another season

Normally keep using the same database; its associates and earlier applications remain available. Prepare and register the reviewed official forms and fees for the new year using [the forms guide](../forms/README.md). New processes use that active package.

If starting from saved files, extract the ZIP and select `renewal-base.json` in **Arquivo anual → Reutilizar uma base anual**. Preview the counts, then click **Importar esta base**. A fresh installation adopts the archive's club identity; configure its club details and defaults separately. A populated installation accepts bases only from the same club. Existing people are matched by stable UUID and preserved, including corrections made after export. New people are added. NIF conflicts under different IDs are rejected rather than silently merged. Do not edit or regenerate the stable IDs. Imported prior choices are idempotent and existing references for that person/year/kind are preserved.

The export preserves source values, including legacy date text, in both JSON records. During base-import preview, recognized date values are normalized to `YYYY-MM-DD`; supported local formats are `DD/MM/YYYY`, `DD-MM-YYYY` and `DD.MM.YYYY`. Unusable birth/document dates are left blank for new associates, with their original text appended to notes for review. The preview lists affected fields before import. No date is invented. Existing associate records and corrections are preserved, and the input file is not modified. Missing dates still need completion before using a final license form.

CSV date columns are displayed as `dd/mm/yyyy`; timestamp columns retain the recorded time and timezone after the Portuguese date. Database and JSON records remain ISO for reliable calculations and reimport. Notes, references and other text columns are preserved as text, even when they resemble dates.

Explicitly deleted canceled preparations and their payment/document rows are absent from later annual exports; their deletion audit remains in the full database backup. Previously downloaded archives are not modified by deletion and may still contain those records and scans. Canceling alone continues to preserve a process in history and annual exports.

Choose **Novo processo** for each person who is actually renewing. When earlier choices exist for that person and license type, step 1 offers **Aplicar escolhas anteriores**. Choose the source season. The application takes modalities and topics still present in the current catalog; review the base topic and every optional topic at step 3. The club fee and topic prices use current configuration/catalog. A change from LA to LP requires selecting the appropriate new topics manually.

No previous payment, federation submission, signature, medical validity, card delivery or gift delivery is carried into a new process. Personal data is reused; process evidence must be confirmed for the new year. No processes are automatically created for all associates. The current supplied official license package is 2027; a later year needs its reviewed package before PDF preparation.

## Archive versus full restore

Annual import starts a new season from people and choices. It does not restore previous transactions into a new installation. For exact recovery, retain the full ZIP backup from **Importação e definições**, including the SQLite database and document folders. Follow the restore instructions in the root README. Both kinds of archive contain personal and medical material and should be kept in the club's protected storage.
