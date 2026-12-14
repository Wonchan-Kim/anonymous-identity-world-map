# University Wi-Fi Anonymous Identity Globe

Interactive country-level visualization of anonymous-identity guidance for
eduroam and institution-operated school Wi-Fi networks.

The 14 December 2026 release covers 13,067 institutions in 157 country and
territory cohorts. We identified eligible Android routes at 3,700 institutions
(28.32%). We classified 2,763 guide observations across 2,211 institutions.
The 2,228 institutions with Android onboarding overlap with the manual sample.
Coverage includes eligible guides awaiting identity classification.

[Search the 365-school review](research/recheck-365/) (한국어).
After checking 105 institutions again, the team verified the selected material at
293 institutions and obtained partial evidence at 72. One additional web sign-in
brought the portal count in the 2,299-institution follow-up to 100. Restricted
documents remain a separate count of 39.

[Browse the Africa review](research/africa-134/) (한국어).
This selection of 134 institutions overlaps the group of 105 at 17 schools.
The team checked selected material at 21, obtained partial evidence at 67 and
could not verify relevant source text at 46. Neither follow-up added an eligible
Android route. The [African country summary](data/africa-review-summary.json)
now reflects the 202 covered institutions already included in the global totals.
Only selected editorial notes and public citations are included.

Both sites link to [`research/`](research/) for global and country counts.
The profile site at [`securew2/`](securew2/) retains its CAT, geteduroam and
SecureW2 configuration snapshots and has a separate `#easyroam` adoption view.
Germany has 68 easyroam institutions included in the current onboarding ledger.
The KHSB Berlin hold was resolved on 6 December 2026 by rereading its own
official easyroam adoption page and the explicitly linked DFN Android procedure.
No easyroam reconciliation holds remain. These are adoption records, not XML field-presence or
runtime transmission results. easyroam is already included in the onboarding
totals and must not be added again.

Public aggregate exports live in `data/global-research-summary.json`,
`data/country-research-results.json` and `data/germany-easyroam.json`. Raw captures,
local evidence paths and access credentials are not part of the release.

To rebuild within the local USRA workspace, run
`python3 tools/build_global_release.py [USRA-project-directory]` (the legacy
`node tools/build_research_overrides.mjs` entry point forwards to it).
Validate with `node tools/verify_site.mjs`. The builder reads reconciled saved
inputs and does not run web searches or modify research source ledgers.

The main visualization contains aggregated country-level values. The separate
`china-review/` workbench publishes an allowlisted China research snapshot:
school names, reviewed guide classifications, public source links, research
notes, and the previously inspected configuration figures. It does not publish
raw source captures, manual-review CSVs, credentials, or API keys.

The [China peer-review workbench](https://wonchan-kim.github.io/anonymous-identity-world-map/china-review/)
has a Chinese interface and separates unread source candidates from confirmed
Android EAP procedures. Reviewer input is saved in the reviewer's browser and
must be exported as JSON and returned to the research team; no comments are
uploaded to this repository or automatically merged into research data.

## GitHub Pages

The site entry point is `index.html`. In the repository settings, enable GitHub
Pages from the `main` branch and the repository root.

