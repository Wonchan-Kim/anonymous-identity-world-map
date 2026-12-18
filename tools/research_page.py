"""Render the public results from reviewed aggregates only."""
import csv
from datetime import date
from html import escape


LABELS = {
    'not_mentioned': ('No instruction', 'The guide omits the field or shows it without directions.'),
    'explicit_blank': ('Explicit blank', 'Leaving the field empty is the sole or preferred action.'),
    'explicit_value': ('Separate value', 'The guide specifies a value different from the login.'),
    'same_as_identity': ('Same as Identity', 'The user repeats the account identity.'),
    'multiple_options': ('Multiple options', 'The guide gives several choices without ranking them.'),
    'free_choice': ('Free choice', 'The user may enter any value.'),
}
EVIDENCE = {
    'automated': 'App or profile',
    'captive_portal': 'Captive portal',
    'other_excluded': 'Shared key, registration or other method',
    'credentials_required': 'Access restricted',
    'guide': 'Access error, specific guide identified',
    'candidate': 'Access error, candidate unverified',
    'service_only': 'Service notice',
    'insufficient': 'Incomplete evidence',
    'other_material': 'Other material',
    'no_source': 'Unsuccessful search',
    'unspecified': 'Mixed or administrative records',
}


def _row(first, *values, attrs=''):
    return ('<tr' + attrs + '><th scope="row">' + escape(first) + '</th>'
            + ''.join('<td>' + escape(str(x)) + '</td>' for x in values) + '</tr>')


def _table(title, labels, rows, body_id=''):
    head = ''.join('<th scope="col">' + escape(v) + '</th>' for v in labels)
    attrs = ' id="' + body_id + '"' if body_id else ''
    return (f'<div class="table-wrap" role="region" aria-label="{escape(title)}" tabindex="0">'
            f'<table><thead><tr>{head}</tr></thead><tbody{attrs}>\n'
            + '\n'.join(rows) + '\n</tbody></table></div>')


def _num(n):
    return f'{int(n):,}'


def _pct(n, d):
    return f'{int(n) / int(d):.2%}' if int(d) else '—'


def render_research(summary, countries, review_dir):
    """Keep the guide and Android denominators separate throughout the page."""
    def read(name):
        with (review_dir / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))

    coverage = {r['region']: r for r in read('Coverage')}
    world = coverage['All']
    n = world['sample']
    counts = summary['global_university_counts']
    regions = {r['region']: r for r in summary['regions']}
    android = 'Android_onboarding_universities'
    manual = 'eligible_manual_including_holds_universities'
    overlap = 'eligible_manual_and_onboarding'
    union = 'inclusive_union'
    missing = 'without_verified_eligible_route'
    easy = summary['easyroam']['included_in_current_onboarding_cohort']
    germany = next(c for c in countries if c['country_code'] == 'DE')
    day = date.fromisoformat(summary['compiled_on'])
    assert len(countries) == len({r['country_code'] for r in countries}) == 159
    assert int(n) == counts[union] + counts[missing]
    assert counts[manual] + counts[android] - counts[overlap] == counts[union]
    assert int(world['any_guide']) == int(world['eduroam']) + int(world['campus']) - int(world['both_networks'])
    assert int(world['union']) == int(world['any_guide']) + int(world['method_only'])

    evidence = {r['category']: r for r in read('Unconfirmed') if r['region'] == 'All'}
    instructions = {r['label']: r for r in read('Instructions')}
    example = instructions['no_account_name']
    compare = {r['sample']: r for r in read('Comparison') if r['label'] == 'no_account_name'}
    values = {r['group']: r for r in read('Values')}
    assert sum(int(evidence[k]['institutions']) for k in EVIDENCE) == int(world['no_guide'])
    assert sum(int(instructions[k]['procedures']) for k in LABELS) == int(example['total'])
    assert example['procedures'] == values['all']['examples']
    assert example['total'] == values['all']['n']

    def grade(k):
        t = instructions[k]
        label, meaning = LABELS[k]
        return _row(label, _num(t['procedures']), t['pct'] + '%', t['equal_weight_pct'] + '%', meaning)

    def network(key, label):
        item = compare[key]
        def cell(net, pct):
            return f"{_num(item[net])} / {_num(item[net + '_n'])} ({item[pct]}%)"
        return _row(label, cell('eduroam', 'ed_pct'), cell('campus', 'ca_pct'), item['gap'] + ' pp')

    def profile(key, label):
        r = values[key]
        return _row(label, *(_num(r[f]) for f in ('n', 'anonymous', 'realm_only', 'fixed_alias', 'examples')),
                    r['pct'] + '%', r['without_alias_pct'] + '%')

    def region(name):
        r = coverage[name]
        routes = regions[name]
        return _row(name, _num(r['sample']), _num(r['any_guide']), r['guide_pct'] + '%',
                    _num(r['method_only']), _num(r['classified_manual']), _num(r['no_name_institutions']),
                    _num(routes[android]), _num(routes[union]), _num(routes[missing]))

    def country(c):
        code = c['country_code']
        area = coverage[code]
        assert int(area['sample']) == c['universities'] == c[union] + c[missing]
        assert int(area['any_guide']) == c['public_guides']['with_guide']
        assert int(area['classified_manual']) == c['classified_manual_universities']
        return _row(c['country'], _num(c['universities']), _num(area['any_guide']),
                    _num(area['classified_manual']), _num(area['no_name_institutions']),
                    _num(c[android]), _num(c[union]), _num(c[missing]), _pct(c[union], c['universities']),
                    attrs=f' data-country="{escape(c["country"].casefold())}" data-code="{escape(code)}"')

    evidence_table = _table('Evidence when no guide qualified',
        ['Primary finding', 'Institutions', 'Of those without a guide', 'Of the full sample'],
        [_row(label, _num(evidence[k]['institutions']), evidence[k]['share_pct'] + '%',
              evidence[k]['full_pct'] + '%') for k, label in EVIDENCE.items()])
    instruction_table = _table('Instructions for Anonymous identity',
        ['Instruction', 'Procedures', 'Share', 'Equal weight', 'Meaning'], [grade(k) for k in LABELS])
    network_table = _table('Institutions showing at least one example without an account name',
        ['Institution sample', 'eduroam', 'Campus Wi-Fi', 'Difference'],
        [network('full', 'All eligible institutions'), network('matched', 'Same institutions')])
    profile_table = _table('Outer identity formats by source',
        ['Source', 'Records', 'Anonymous', 'Realm only', 'Fixed alias', 'No account name', 'Share', 'Excl. aliases'],
        [profile(key, label) for key, label in [
            ('eduroam', 'Manual eduroam'), ('campus', 'Manual campus Wi-Fi'), ('all', 'All manual procedures'),
            ('geteduroam', 'geteduroam'), ('CAT', 'CAT'), ('SecureW2', 'SecureW2')]])
    continent_table = _table('Guide coverage by continent',
        ['Continent', 'Sample', 'Public guides', 'Guide coverage', 'Method only', 'Classified manual',
         'No account name', 'Onboarding', 'Android route', 'No verified route'],
        [region(name) for name in ('Africa', 'Asia', 'Europe', 'North America', 'Oceania', 'South America')])
    country_table = _table('Country and territory results',
        ['Country / territory', 'Sample', 'Public guides', 'Classified manual', 'No account name',
         'Onboarding', 'Android route', 'No verified route', 'Android coverage'],
        [country(c) for c in sorted(countries, key=lambda c: c['country'].casefold())], 'country-results')

    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Global Android Wi-Fi research results</title>
<style>{_STYLE}</style></head><body>
<header>
<nav aria-label="Maps"><a href="../">Guide map</a><a href="../securew2/">Profile maps</a><a href="../securew2/#easyroam">easyroam</a></nav>
<h1>Global Android Wi-Fi research results</h1>
<p class="muted">Updated {day.day} {day:%B %Y} · {len(countries)} countries and territories · Review dates vary by institution</p>
<p class="lead"><strong>{_num(example['procedures'])} of {_num(example['total'])} manual Android procedures ({example['pct']}%)</strong>
showed an outer identity without the user’s account name. These examples appeared at
{_num(world['no_name_institutions'])} of {_num(world['classified_manual'])} institutions with classified procedures
({_pct(world['no_name_institutions'], world['classified_manual'])}).</p>
<nav aria-label="Results"><a href="#coverage">Coverage</a><a href="#instructions">Manual setup</a>
<a href="#networks">Network comparison</a><a href="#profiles">Profiles</a><a href="#countries">Country results</a><a href="#downloads">Downloads</a></nav>
</header>
<main>
<section id="coverage"><h2>Public guide coverage</h2>
<div class="cards">
<div><strong>{_num(n)}</strong>Institutions sampled</div>
<div><strong>{_num(world['any_guide'])}</strong>Qualifying public guide <small>{world['guide_pct']}% of the sample</small></div>
<div><strong>{_num(world['method_only'])}</strong>Connection method only <small>{_pct(world['method_only'], n)} of the sample</small></div>
<div><strong>{_num(world['union'])}</strong>Guide or method <small>{_pct(world['union'], n)} of the sample</small></div>
</div>
<p>We counted public instructions for members on any platform. We excluded procedures limited to visitors or temporary event accounts. Guides covered eduroam at {_num(world['eduroam'])} institutions and campus Wi-Fi at {_num(world['campus'])}. The {_num(world['both_networks'])} with both count once in the total. A missing guide does not establish that Wi-Fi was unavailable.</p>
<p>We classified manual Android guidance at {_num(world['classified_manual'])} institutions. At {_num(world['confirmed_pending'])} others, incomplete figures, unclear device defaults or conflicting evidence prevented us from classifying the field. The strongest evidence at {_num(world['general'])} institutions was a general connection guide. Another {_num(world['installer'])} had only app or profile installation instructions.</p>
<details><summary>Evidence for the {_num(world['no_guide'])} institutions without a qualifying public guide</summary>
<p>Each institution has one primary finding. The first three rows account for {_num(world['method_only'])} institutions ({evidence['routes']['share_pct']}% of those without a qualifying guide). An access error records an earlier review attempt.</p>{evidence_table}</details>
<h3>Android setup routes</h3>
<p>We verified an Android setup route at <strong>{_num(counts[union])} institutions ({_pct(counts[union], n)})</strong>.
Of these, {_num(counts[manual])} had manual steps and {_num(counts[android])} had app or profile onboarding. The {_num(counts[overlap])} with both count once. Onboarding can be documented even when a public guide is unavailable. We found no verified Android route at {_num(counts[missing])} institutions.</p>
</section>
<section id="instructions"><h2>Manual Android setup</h2>
<p>Each procedure has one primary instruction for the <em>Anonymous identity</em> field. We used the recommended first action when a guide also gave a fallback. The equal-weight column averages the shares within institutions, giving each institution the same weight.</p>
<div class="instructions">{instruction_table}</div>
<p>A separate check counted any complete example omitting the account name, including optional and fallback values. This measure spans the six labels. It covers {example['pct']}% of procedures and averages {example['equal_weight_pct']}% with equal weight per institution.</p>
</section>
<section id="networks"><h2>eduroam and campus Wi-Fi</h2>
<p>We counted institutions that showed at least one example omitting the account name. Restricting the comparison to the same {_num(compare['matched']['eduroam_n'])} institutions with classified procedures for both networks narrowed the difference from {compare['full']['gap']} to {compare['matched']['gap']} percentage points.</p>
{network_table}
<p class="muted">Differences use unrounded institution shares, eduroam minus campus Wi-Fi, in percentage points (pp).</p>
</section>
<section id="profiles"><h2>Outer identity formats</h2>
<p>Manual procedures show examples. Automated profiles contain stored settings. The share combines <em>anonymous</em> with or without a realm, a realm alone and a fixed group alias. The last column excludes aliases from the numerator.</p>
{profile_table}
<p>We counted {_num(int(values['eduroam']['n']) + int(values['campus']['n']) - int(values['all']['n']))} shared procedures in both network rows and once in the manual total. Profile collections overlap, so we report them separately. The records do not establish which identity a device transmits.</p>
<h3>German easyroam adoption</h3>
<p>{_num(easy)} of {_num(germany['universities'])} German institutions ({_pct(easy, germany['universities'])}) adopted easyroam. They are already included in Germany’s {_num(germany[android])} institutions with Android onboarding. We counted adoption separately from stored identity values. <a href="../securew2/#easyroam">Browse institutions and sources</a>.</p>
</section>
<section id="countries"><h2>Country and territory results</h2>
<p>The tables count institutions. “No account name” counts those with a classified manual procedure showing at least one example that omits the account name. Each institution appears in one continent.</p>
{continent_table}
<div class="find"><label for="country-search">Find a country or territory</label>
<input id="country-search" type="search" autocomplete="off" placeholder="Country, territory or two-letter code" aria-controls="country-results">
<span id="country-count" class="muted" aria-live="polite">{len(countries)} countries and territories</span></div>
{country_table}
<p id="empty" hidden>No matches. Try another name or country code.</p>
<p class="muted">Android coverage is the share of institutions with manual steps, onboarding or both. The public guide count includes other platforms.</p>
</section>
<section id="downloads"><h2>Downloads</h2>
<ul>
<li><a href="../data/public-guide-coverage.csv">Public guide counts by country (CSV)</a></li>
<li><a href="../data/coverage-by-region.csv">Coverage by region (CSV)</a></li>
<li><a href="../data/guide-dispositions.csv">Evidence without a qualifying guide (CSV)</a></li>
<li><a href="../data/manual-instructions.csv">Manual Android instructions (CSV)</a></li>
<li><a href="../data/network-comparison.csv">Network comparison (CSV)</a></li>
<li><a href="../data/outer-identity-formats.csv">Outer identity formats (CSV)</a></li>
<li><a href="../data/global-research-summary.json">Global summary (JSON)</a></li>
<li><a href="../data/country-research-results.json">Country results (JSON)</a></li>
<li><a href="../data/germany-easyroam.json">easyroam adoption evidence (JSON)</a></li>
</ul></section>
</main>
<script>{_SEARCH}</script></body></html>
'''


_STYLE = """
:root{color-scheme:light dark;font:16px/1.55 system-ui,sans-serif;--paper:#fff;--ink:#19283c;--muted:#4e6074;--line:#dce3eb;--accent:#164bb2;--tint:#f2f6fc}
@media(prefers-color-scheme:dark){:root{--paper:#121a27;--ink:#e9effb;--muted:#b3c1d5;--line:#37465a;--accent:#a4c8ff;--tint:#1a283b}}
*{box-sizing:border-box}body{max-width:1180px;margin:auto;padding:clamp(16px,4vw,42px);color:var(--ink);background:var(--paper);font-variant-numeric:tabular-nums}
a{color:var(--accent);text-underline-offset:3px}nav{display:flex;gap:.55rem 1.25rem;flex-wrap:wrap;font-size:.94rem}
h1,h2,h3{line-height:1.18;letter-spacing:-.025em;margin:0 0 .75rem}h1{font-size:clamp(1.9rem,4vw,2.6rem);margin:2rem 0 .5rem}h2{font-size:1.55rem}h3{margin-top:1.65rem}
section{border-top:1px solid var(--line);padding:2rem 0 .2rem;margin-top:1.75rem}
p{max-width:87ch;margin:.7rem 0 1rem}.lead{font-size:1.15rem;max-width:78ch;margin:1.45rem 0}.muted,small{font-size:.9rem;color:var(--muted)}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:1.35rem 0}.cards div{padding:1rem;border:1px solid var(--line);border-radius:12px;font-size:.94rem}
.cards strong{display:block;font-size:1.85rem;line-height:1.2;margin:0 0 .38rem}.cards small{display:block;margin-top:.25rem}
.cards div:last-child{background:var(--tint)}details{border-inline-start:3px solid var(--line);padding-left:1rem}summary{cursor:pointer;color:var(--accent);font-weight:550}
.table-wrap{max-height:31rem;overflow:auto;border:1px solid var(--line);border-radius:10px;margin:1.2rem 0}
table{border-collapse:separate;border-spacing:0;width:100%;font-size:14px;line-height:1.4}
th,td{padding:.7rem .74rem;text-align:right;white-space:nowrap;border-bottom:1px solid var(--line)}
thead th{position:sticky;top:0;background:var(--tint);z-index:2;font-weight:600}th:first-child{text-align:left;position:sticky;left:0}
thead th:first-child{z-index:3}tbody th{background:var(--paper);font-weight:540;white-space:normal;min-width:8rem}
tbody tr:last-child>*{border-bottom:0}tbody tr:hover>*{background:var(--tint)}
.instructions tr>:last-child{text-align:left;white-space:normal;min-width:16rem}
.find{display:flex;flex-wrap:wrap;align-items:center;gap:.6rem 1rem;margin-top:2rem}label{font-weight:600}
input{background:var(--paper);color:var(--ink);border:1px solid var(--muted);border-radius:7px;font:inherit;padding:.6rem .8rem;max-width:100%;width:23rem}
ul{columns:2;column-gap:2.5rem;padding-left:1.2rem}li{break-inside:avoid;padding-bottom:.45rem}[hidden]{display:none!important}
@media(max-width:850px){.cards{grid-template-columns:repeat(2,1fr)}}
@media(max-width:610px){ul{columns:1}th,td{padding:.6rem}.cards{gap:8px}.cards div{padding:.8rem}.cards strong{font-size:1.55rem}.find input{width:100%}tbody th{max-width:8rem}nav{font-size:.9rem}}
"""


_SEARCH = """
const rows = Array.from(document.querySelectorAll('#country-results tr'));
const search = document.getElementById('country-search');
const count = document.getElementById('country-count');
function filterCountries() {
  const term = search.value.trim();
  const q = term.toLowerCase();
  const useCode = /^[A-Z]{2}$/.test(term) && rows.some(row => row.dataset.code === term);
  let total = 0;
  for (const row of rows) {
    row.hidden = useCode ? row.dataset.code !== term :
      !row.dataset.country.includes(q) && row.dataset.code.toLowerCase() !== q;
    if (!row.hidden) total++;
  }
  count.textContent = total + ' of ' + rows.length + ' countries and territories';
  document.getElementById('empty').hidden = total !== 0;
}
search.addEventListener('input', filterCountries);
filterCountries();
"""
