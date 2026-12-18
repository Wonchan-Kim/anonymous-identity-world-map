# University Wi-Fi and anonymous identity

[Guide map](https://wonchan-kim.github.io/anonymous-identity-world-map/) ·
[Android profile maps](https://wonchan-kim.github.io/anonymous-identity-world-map/securew2/) ·
[Results and downloads](https://wonchan-kim.github.io/anonymous-identity-world-map/research/)

## Coverage

The 17 December 2026 release covers 13,115 institutions in 159 countries and
territories. We found [public instructions for members](data/public-guide-coverage.csv)
at 3,104 institutions (23.67%). Of these, 2,026 had eduroam guides, 1,477 had
campus Wi-Fi guides and 399 had both. The most specific evidence was classified
manual Android guidance at 2,241 institutions, manual steps with unresolved
identity guidance at 21, general connection instructions at 397 and installer
guides at 445.

Of the 10,011 institutions without a qualifying public guide, 1,710 had a
documented connection method. In total, 4,814 institutions (36.71%) had a
guide or a documented method. A search that found neither leaves service
availability unknown. See the [regional results](data/coverage-by-region.csv)
and [evidence categories](data/guide-dispositions.csv).

Android setup was documented at 3,713 institutions (28.31%). This counts
2,262 with manual steps and 2,240 with app or profile onboarding, including
789 with both. Public guides can cover any platform. Android onboarding can
be documented even when public installation instructions are unavailable.
These two measures overlap.

## Manual procedures and automated profiles

The [six primary instructions](data/manual-instructions.csv) describe what
users are told to enter in the Anonymous identity field. We separately
counted complete examples that omit the account name, including optional
and fallback values. Such examples appeared in 198 of 2,784 manual
procedures (7.11%) at 183 of 2,241 institutions (8.17%). Eleven procedures
covered both networks and count once globally.

The [network comparison](data/network-comparison.csv) measures the share
of institutions with at least one such example. The difference between
eduroam and campus Wi-Fi was 8.75 percentage points across the full groups
and 1.42 points among the 352 institutions with both networks.

The [profile comparison](data/outer-identity-formats.csv) counts stored
values that omit the account name in each collection. We found 1,265 of
3,237 geteduroam profiles (39.08%), 622 of 1,626 CAT profiles (38.25%)
and 15 of 160 SecureW2 profiles (9.38%). The collections overlap. Neither
a guide nor a stored value establishes what a device transmits.

[German easyroam adoption](https://wonchan-kim.github.io/anonymous-identity-world-map/securew2/#easyroam)
covers 68 institutions already counted under Android onboarding. These
records document adoption only.

## Rebuilding

Run `python3 tools/build_global_release.py [USRA-project-directory]` in the
local research workspace and validate with `node tools/verify_site.mjs`.
The builder reads saved regional ledgers, onboarding decisions and the final
study tables. Only aggregate study tables are exported to this site.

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

