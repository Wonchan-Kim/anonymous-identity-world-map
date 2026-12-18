# University Wi-Fi Anonymous Identity Globe

Interactive country-level visualization of anonymous-identity guidance for
eduroam and institution-operated school Wi-Fi networks.

The 17 December 2026 release covers 13,115 institutions in 159 countries and
territories. We found [public guides](data/public-guide-coverage.csv) at
3,105 institutions (23.68%). Of these, 2,022 had eduroam guides, 1,482 had
campus Wi-Fi guides and 399 had both. At 383 institutions the most specific
evidence was a general guide, including five with readable connection steps
but incomplete screenshots. Two further mobile guides could not be retrieved.
The total without a confirmed public guide is 10,010.

We verified an Android route at 3,726 institutions (28.41%). The 2,281
institutions with manual Android procedures and the 2,240 with Android
onboarding overlap at 795 institutions. We classified 2,800 manual procedures
at 2,239 institutions. Another 42 institutions had verified procedures with
unresolved identity guidance, including 12 that also had onboarding.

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
Validate with `node tools/verify_site.mjs`. The builder requires the December and regional ledgers, the Oceania decisions and the local
13,115-institution guide coverage table in the USRA workspace. It reads saved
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

