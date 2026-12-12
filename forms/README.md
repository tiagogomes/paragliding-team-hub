# Versioned original forms

The blank source PDFs, their field mappings and their federation fee catalog belong together. Do not overwrite a released revision when the federation changes a file.

```text
forms/
  registry.json                 # active package and retained registered revisions
  fpvl/
    2027/
      v1/
        LP.pdf                  # original pilot form, bytes preserved
        LA.pdf                  # original student form, bytes preserved
        fields.json             # exact PDF field names, data sources and known repairs
        fees.json               # topics, checkbox fields and federation prices in cents
        manifest.json           # year/revision, approval status, references and hashes
      v2/
        LP.pdf                  # original updated pilot form (V2), bytes preserved
        fields.json             # V2 pilot mapping; no visible-widget repair needed
        fees.json               # renamed IPPI field, passenger insurance, instructor activation
        manifest.json           # refers to unchanged v1 LA and IPDJ medical templates
  ipdj/
    2022-12/
      v1/
        medical.pdf             # original medical form, bytes preserved
        fields.json             # identification-only mapping
        manifest.json           # issuer/edition and source metadata
```

The IPDJ medical form has its own edition because it may remain unchanged across several licensing years. Each FPVL package explicitly refers to the medical PDF and mapping to use with that season. Original filenames are retained in manifest metadata, while the physical files have concise role names.

## Current behavior

- `registry.json` selects the package for new applications and retains archived package IDs.
- Each application stores its `template_package` and content fingerprint. Existing legacy 2027 applications are bound to `fpvl/2027/v1` without changing their prices or personal snapshots.
- The package contains both the filling map and federation prices; club fees remain part of club configuration/application snapshots.
- Generation uses the process's stored package, not whichever revision is active today.
- File, mapping and fee hashes are checked. If an old revision is changed in place, generation fails with an explanation instead of silently producing a different form.
- Only registered packages marked `validated` can be used by the application. Unreviewed files are not auto-activated.
- The full backup includes this forms library, archived revisions and registry, along with club data, scans and branding.
- Blank template PDFs under this folder are permitted by `.gitignore` so they can be preserved with source control. Associate spreadsheets, signed documents and generated PDFs remain excluded elsewhere.

## Field mapping format

`fields.json` maps exact PDF field names to sources such as `person.name`, `club.club_name`, `application.instructor` or `computed.birth_date`. The application supplies computed formatting for dates, postal-code components, the LP number without the printed PRT prefix, and the short medical club name.

The JSON also declares discipline checkboxes and known, template-specific repairs. Archived LP v1 requires binding visible widgets to the canonical field tree; LP v2 already has correctly linked fields and declares no repair. The supplied LA revision requires correcting its sex dropdown. Do not assume a new year's form has the same defects. New calculations, field types, export-state conventions or business rules can still require code changes.

## When a new year's forms arrive

1. Create a new folder, for example `fpvl/2028/v1/`, and put the actual new blank LP/LA originals there. Do not relabel 2027 PDFs as 2028.
2. Copy the metadata structure into that folder as a starting point. Give the manifest a new ID/year/revision and `status: "draft"`. Point its PDF, mapping and fee references to the new files. Reuse the existing IPDJ edition only if it is still the intended medical form.
3. Inspect the candidate's pages, fields and checkbox/choice states. The inspector can read a draft without adding it to the production registry:

   ```powershell
   python tools/inspect_form_package.py fpvl/2028/v1 --compare fpvl/2027/v1
   ```

   It reports missing mapped fields, added/removed field names, choice states and current PDF/mapping hashes. It does not certify that labels, legal text, fees or layout are correct.

4. Review the actual printed form, not just field names. Adapt `fields.json`, `fees.json`, repair declarations and any affected code/business rules. Record the actual file/mapping/fee SHA-256 values in the manifest. Check default/optional topics and discounts against the supplied year's forms.
5. In an isolated development/test copy, register the candidate for synthetic testing. Generate representative LP/LA/medical samples, reopen their field data, inspect widget appearances and render all pages. Cover first issue, renewal, optional topics, accented/long names and any changed fields. Keep live club records out of these test outputs. A candidate must not be labelled validated in the shared installation before this review is complete.
6. Once review passes, record its validation evidence, mark the candidate `validated`, add it to the production registry and select it as active. Keep all earlier registered packages and files. Restart the application and check the active version shown in its header.
7. Confirm that a saved older application still generates using its own archived package. Do not recalculate historic payment obligations from the new year's catalog.

If a correction arrives during the same year, create `v2` instead of editing `v1`. New processes can use v2; saved v1 processes stay on v1. Moving an existing process to a different revision is not supported automatically and requires a deliberate workflow decision.

The active real package is FPVL 2027 v2, reviewed on 2026-12-12. Its original `Formulario_03_LP_2027_V2.pdf` has 36 correctly linked fields. The IPPI checkbox is now `F03_LP_IPPI-CARTAO`; the new `F03_LP_LINST` checkbox selects optional annual instructor activation (€100). The €60 bi-place insurance topic now follows the printed passenger-insurance label. Other printed prices are unchanged. LA and MED reuse their exact archived templates and mappings. Synthetic renewal and issue samples were reopened to verify field/widget values, checkbox appearance states and unfilled signature sections, then rendered and visually checked. Archived v1 files and fingerprints remain unchanged. Folder organization does not imply that 2028 forms have been supplied or reviewed.

The sidebar licensing-year selector can use every reviewed year registered here. `active_package` supplies the initial/default year and preferred revision for its own year. For another selected year, new processes use its latest validated revision. Setting a new global default does not prevent reviewing or preparing an earlier registered year. Saved processes always retain their pinned package. Registering a draft alone does not make that year available for preparation.
