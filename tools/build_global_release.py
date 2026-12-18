"""Publish allowlisted aggregates from the saved, reconciled USRA research snapshot."""
from pathlib import Path
from string import Template
from collections import Counter, defaultdict
import hashlib
from reconcile_release import reconcile
from oceania_release import integrate
from profile_final import revise_profiles
from research_page import render_research
import html
import json
import re
import sys
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parents[1]
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO.parents[1]
BRIEF = ROOT / 'research_work/global_results_briefing_2026-12-06'
BASE_DATE = '2026-12-14'
DATE = '2026-12-17'
CATS = ['not_mentioned', 'explicit_blank', 'explicit_value', 'same_as_identity', 'multiple_options', 'free_choice']

def read(path):
    return json.loads(Path(path).read_text())

def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')

def write_json(name, value):
    (REPO / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')

summary = read(BRIEF / 'summary.json')
countries = read(BRIEF / 'country_results.json')['countries']
assert read(BRIEF / 'validation.json')['valid']
universities, observations = reconcile(ROOT / 'research_work', summary, countries, CATS, BASE_DATE)
totals = integrate(ROOT, REPO, DATE, summary, countries, universities, observations, CATS)

# Use the same counts for the guide map, the profile banner and the results page.
guides = summary['public_guides']
mix = guides['primary_evidence']
examples = summary['no_account_name']
def render_counts(template):
    return Template(template).substitute(
        guides=f"{guides['with_guide']:,}", guide_pct=f"{guides['coverage_percent']:.2f}%",
        eligible=f"{totals['inclusive_union']:,}", route_pct=f"{totals['coverage_percent']:.2f}%",
        classified=f"{totals['classified_manual_universities']:,}", procedures=f"{len(observations):,}",
        examples=examples['procedures'], example_pct=f"{examples['procedure_percent']:.2f}%",
        schools=examples['institutions'], example_school_pct=f"{examples['institution_percent']:.2f}%")

# Reconcile the dated effective ledger with the source-verified KHSB decision.
offering_rows = read(ROOT / 'research_work/asia_europe_classification_2026-11-30/Android_onboarding_offerings.json')['Europe']
easy_rows = [r for r in offering_rows if r['country'] == 'Germany' and 'easyroam' in r['record'].get('mechanism', '').lower()]
resolution = read(ROOT / 'Germany_Easyroam_KHSB_Resolution_2026-12-06.json')
assert resolution['decision'] == 'include_verified_Android_easyroam_onboarding'
assert resolution['manual_identity_category'] is None
assert not any(r['institution_key'] == resolution['institution_key'] for r in easy_rows)
assert next(u for u in universities if u['global_key'] == resolution['global_key'])['Android_onboarding'] is True
easy_rows.append({'institution_key': resolution['institution_key'], 'country': 'Germany', 'record': resolution})
strict = read(ROOT / 'Germany_Easyroam_Strict_Recheck_2026-11-23.json')
strict_by_key = {r['institution_key']: r for r in strict['institutions']}
easy_by_key = defaultdict(list)
for row in easy_rows:
    easy_by_key[row['institution_key']].append(row)

def public_url(value):
    if not isinstance(value, str) or not value.startswith(('https://', 'http://')):
        return None
    parsed = urlsplit(value)
    if not parsed.hostname or parsed.username or parsed.password:
        return None
    if any(s in value.lower() for s in ['access_token=', 'refresh_token=', 'client_secret=', 'api_key=']):
        return None
    return value

easy_institutions = []
for key in sorted(set(easy_by_key) | set(strict_by_key)):
    saved = strict_by_key.get(key, {})
    effective = easy_by_key.get(key, [])
    sources = []
    for own in saved.get('own_publication_observations', []):
        sources.append({'label': 'Institution publication', 'url': own.get('source_url')})
    for cat in saved.get('institutional_CAT_adoptions', []):
        sources.append({'label': 'Institution-specific CAT entry', 'url': 'https://cat.eduroam.org/?idp=' + str(cat['idp'])})
    for offering in effective:
        record = offering['record']
        for field in ['source_url', 'official_url', 'guide_url']:
            if public_url(record.get(field)):
                sources.append({'label': 'Institution evidence', 'url': record[field]})
        for evidence in record.get('evidence_files', []):
            if evidence.endswith(('.response.json', '.download.json')) and (ROOT / evidence).is_file():
                metadata = read(ROOT / evidence)
                url = metadata.get('url') or metadata.get('source_url') or metadata.get('requested_url')
                if public_url(url) and urlsplit(url).hostname not in ['doku.tid.dfn.de', 'www.easyroam.de', 'easyroam.de']:
                    sources.append({'label': 'Institution evidence', 'url': url})
    if key == resolution['institution_key']:
        sources.extend([
            {'label': 'University-adopted DFN instructions', 'url': resolution['provider_index_url']},
            {'label': 'DFN Android 10+ procedure', 'url': resolution['Android_platform_support_evidence_url']},
        ])
    unique_sources = {}
    for source in sources:
        if public_url(source['url']):
            unique_sources.setdefault(source['url'], source)
    assert unique_sources, key
    easy_institutions.append({
        'institution_key': key,
        'institution': saved.get('institution') or effective[0]['record']['institution'],
        'included_in_current_onboarding_cohort': bool(effective),
        'status': 'included' if effective else 'reconciliation_hold',
        'evidence_type': 'Institution-specific CAT adoption + DFN Android support' if saved.get('institutional_CAT_adoptions') else 'Institution publication + DFN Android support',
        'sources': list(unique_sources.values())[:8],
        'note': 'Public adoption evidence; profile provisioning requires institutional authorization.' if effective else 'Retained from the 23 November separate audit, but absent from the effective onboarding ledger. Excluded from the current coverage union pending reconciliation.',
        'native_Android_XML_obtained': False,
        'manual_identity_category_from_easyroam': None,
        'operational_connection_tested': False,
    })
    if key == resolution['institution_key']:
        easy_institutions[-1].update(
            reviewed_on=resolution['reviewed_on'], reconciliation_status='resolved_included',
            own_locally_authored_Android_steps_confirmed=False,
            own_explicit_adoption_of_external_Android_instructions_confirmed=True,
            evidence_type='Institution publication + explicitly adopted DFN Android instructions',
            note='Reverified 6 December 2026: KHSB names its own easyroam institution selection and adopts DFN instructions, which explicitly cover Android 10+. The earlier reconciliation hold is resolved and this institution is included once. Profile provisioning requires institutional authorization.')
easy_institutions.sort(key=lambda r: (not r['included_in_current_onboarding_cohort'], r['institution'].casefold()))
easy = {
    'compiled_on': resolution['reviewed_on'], 'country': 'Germany', 'provider': 'DFN easyroam',
    'included_in_current_onboarding_cohort': len(easy_by_key),
    'saved_institution_records': len(easy_institutions),
    'reconciliation_holds': sum(not r['included_in_current_onboarding_cohort'] for r in easy_institutions),
    'earlier_separate_audit': {'review_date': strict['review_date'], 'institution_records': len(strict['institutions'])},
    'Android_provider_instructions': 'https://doku.tid.dfn.de/de:eduroam:anleitungen:easyroamapp',
    'unit': 'unique institution adoption records, not downloaded or tested profiles',
    'included_in_global_onboarding_total_already': True,
    'profile_field_presence_assessed': False,
    'manual_identity_category': None,
    'runtime_identity_transmission_tested': False,
    'latest_reconciliation': {
        'institution_key': resolution['institution_key'], 'institution': resolution['institution'],
        'reviewed_on': resolution['reviewed_on'], 'decision': resolution['decision'],
        'source_urls': [e['url'] for e in resolution['evidence']],
        'manual_guide_record_delta': 0, 'Android_onboarding_university_delta': 1,
        'native_Android_XML_obtained': False, 'operational_connection_tested': False,
    },
    'institutions': easy_institutions,
}
assert easy['included_in_current_onboarding_cohort'] == 68
assert easy['saved_institution_records'] == 68 and easy['reconciliation_holds'] == 0
(REPO / 'data').mkdir(exist_ok=True)
write_json('data/germany-easyroam.json', easy)
(REPO / 'data/germany-easyroam.js').write_text('const EASYROAM = ' + compact(easy) + ';\n')
public_summary = {k: v for k, v in summary.items() if k not in ['country_results_file', 'universities_file', 'guide_observations_file']}
public_summary['easyroam'] = {k: v for k, v in easy.items() if k != 'institutions'}
write_json('data/global-research-summary.json', public_summary)
write_json('data/country-research-results.json', {'compiled_on': DATE, 'countries': countries})

guide_path = REPO / 'index.html'
outer = guide_path.read_text()
frame = re.search(r'<iframe[\s\S]*?srcdoc="([\s\S]*?)"></iframe>', outer)
assert frame
inner = html.unescape(frame[1])
iso = dict(re.findall(r'\b([A-Z]{2}): "([A-Z]{3})"', (REPO / 'tools/build_research_overrides.mjs').read_text()))
iso.update(dict(zip(
    'AF BH BD BT BN KH TL HK IN ID IR IQ JP JO KW LA LB MO MY MV MN MM NP KP OM PS SG KR LK SY TW TH TM AE UZ VN YE'.split(),
    'AFG BHR BGD BTN BRN KHM TLS HKG IND IDN IRN IRQ JPN JOR KWT LAO LBN MAC MYS MDV MNG MMR NPL PRK OMN PSE SGP KOR LKA SYR TWN THA TKM ARE UZB VNM YEM'.split())))

iso.update(AU='AUS', NZ='NZL')
by_view = defaultdict(list)
for obs in observations:
    for view in obs['members']:
        by_view[(obs['country'], view)].append(obs)

holds = Counter(u['country'] for u in universities if u['eligible_identity_unclassified'])
map_rows = {'eduroam': [], 'schoolWifi': []}
for c in countries:
    assert c['country_code'] in iso, c
    for mode, view in [('eduroam', 'eduroam'), ('schoolWifi', 'school_wifi')]:
        records = by_view[(c['country'], view)]
        counts = Counter(o['category'] for o in records)
        keys = {key for o in records for key in o['members'][view]}
        example_keys = {key for o in records if o['example'] for key in o['members'][view]}
        assert len(keys) <= c['classified_manual_universities']
        row = dict(iso3=iso[c['country_code']], country=c['country'], total=c['universities'],
                   guideFound=len(keys), guideNotFound=c['universities'] - len(keys),
                   profileTotal=len(records), explicitBlank=counts['explicit_blank'],
                   explicitValue=counts['explicit_value'], realIdentity=counts['same_as_identity'],
                   notSpecified=counts['not_mentioned'], multipleOptions=counts['multiple_options'],
                   freeChoice=counts['free_choice'], personalValues=sum(o['personal'] for o in records),
                   noAccountName=sum(o['example'] for o in records), exampleInstitutions=len(example_keys),
                   appProfileUniversities=c['Android_onboarding_universities'],
                   allNetworkCovered=c['inclusive_union'], allNetworkMissing=c['without_verified_eligible_route'],
                   identityHolds=holds[c['country']], publicGuideInstitutions=c['public_guides']['eduroam' if view=='eduroam' else 'campus'],
                   easyroamProfiles=68 if c['country_code'] == 'DE' else 0)
        map_rows[mode].append(row)

block = '''  // BEGIN GENERATED GLOBAL RESEARCH DATA
  const currentResearchRows = ''' + compact(map_rows) + ''';
  const mapData = currentResearchRows;
  for (const currentRows of Object.values(mapData)) {
    for (const row of currentRows) Object.assign(row, {
      anonymousShare: row.profileTotal ? row.noAccountName / row.profileTotal : null,
      reviewComplete: true, identityUnit: "procedures", taxonomy: "six-primary-instructions"
    });
  }
  // END GENERATED GLOBAL RESEARCH DATA'''
inner, n = re.subn(r'  // BEGIN GENERATED GLOBAL RESEARCH DATA[\s\S]*?// END GENERATED GLOBAL RESEARCH DATA',
                   lambda _: block, inner, count=1)
assert n == 1
about = '''  <dialog class="card about-dialog" id="about-data" aria-labelledby="about-title">
    <div class="dialog-header"><h3 id="about-title">About this data</h3><button class="btn btn-ghost" type="button" onclick="this.closest('dialog').close()">Close</button></div>
    <h4>Coverage</h4>
    <p>We reviewed 13,115 institutions in 159 countries and territories. $guides published instructions for members on at least one network, including general connection and app installation guides.</p>
    <h4>Six primary instructions</h4>
    <p>Each readable manual Android procedure receives one label. A guide may omit instructions, specify a blank, give a separate value, repeat the account identity, offer equal choices or allow any value. We use the recommended first action when a guide suggests a fallback.</p>
    <p>An empty screenshot by itself counts as no instruction. We exclude inaccessible material, unresolved guidance, guest-only procedures, web sign-in and shared keys from these charts.</p>
    <h4>Examples without an account name</h4>
    <p>$examples of $procedures procedures ($example_pct) show a complete example omitting the account name. This includes optional and fallback values, even if the primary instruction is to leave the field blank. A separate value can still identify a person.</p>
    <h4>How to read the map</h4>
    <p>Each country shows its highest documented instruction tier on the selected network. Red indicates a personal identifier, orange indicates user choice, yellow indicates a blank and blue indicates a separate nonpersonal value. Gray indicates that no explicit instruction was found. The 0–100 scale orders these tiers. It does not estimate how often a device sends an identifier.</p>
    <h4>Counting institutions and procedures</h4>
    <p>The charts count procedures. Eleven apply to both networks and count once in the global total. A single procedure can serve several institutions. Country coverage counts each institution once. Android onboarding includes the 68 German institutions using easyroam.</p>
  </dialog>'''
inner = re.sub(r'  <dialog class="card about-dialog"[\s\S]*?</dialog>', lambda _: render_counts(about), inner, count=1)
updated_outer = outer[:frame.start(1)] + html.escape(inner, quote=True) + outer[frame.end(1):]
banner = '''<section id="global-review-update">
  <div class="report-bar"><strong>Global research · 17 Dec 2026</strong>
    <nav aria-label="Research pages"><a href="research/">Global results &amp; country counts</a><a href="securew2/">Profile maps</a><a href="securew2/#easyroam">easyroam · 68 institutions</a></nav>
  </div>
  <div class="report-totals">
    <div><strong>13,115</strong> institutions across 159 countries and territories</div>
    <div><strong>$guides</strong> with public guides ($guide_pct)</div>
    <div><strong>$eligible</strong> with an Android setup method ($route_pct)</div>
    <div><strong>$examples / $procedures</strong> manual procedures show an example without an account name ($example_pct)</div>
  </div>
</section>'''
updated_outer = re.sub(r'<section id="global-review-update"[\s\S]*?</section>', lambda _: render_counts(banner), updated_outer, count=1)
guide_path.write_text(updated_outer)

# The profile view uses the same guide counts and the separately checked profile totals.
profile_path = REPO / 'securew2/index.html'
profile = profile_path.read_text()
profile_banner = '''<p id="global-review-update" class="note" style="margin:0 24px 16px"><strong>Guide survey · 17 Dec 2026</strong> · 13,115 institutions across 159 countries and territories · $guides with public guides ($guide_pct) · $eligible with an Android setup method ($route_pct). <a href="../">Guide map</a> · <a href="../research/">Global results &amp; country counts</a> · <a href="#easyroam" onclick="setDataset('easyroam');return false">German easyroam adoption</a></p>'''
profile, n = re.subn(r'<p id="global-review-update"[\s\S]*?</p>', lambda _: render_counts(profile_banner), profile, count=1)
assert n == 1
profile_path.write_text(revise_profiles(ROOT, REPO, profile))

research_dir = REPO / 'research'
research_dir.mkdir(exist_ok=True)
review_dir = ROOT / 'output/overleaf/Review/Study-review'
(research_dir / 'index.html').write_text(render_research(public_summary, countries, review_dir))

write_json('data/research-release.json', {
    'release': DATE, 'countries': len(countries), 'roster_institutions':len(universities),
    'eligible_union': totals['inclusive_union'], 'classified_guide_records': len(observations),
    'public_guides':summary['public_guides'], 'no_account_name': examples,
    'easyroam_included_institutions': 68, 'easyroam_reconciliation_holds': 0,
    'sources_are_saved_research': True, 'follow_up': summary['follow_up'],
    'profile_assets_sha256': {str(p.relative_to(REPO)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((REPO / 'securew2/data').glob('*')) if p.is_file()},
})
print(json.dumps({'published_country_rows_per_network': len(countries), 'manual_observations': len(observations), 'easyroam_included': 68, 'easyroam_hold': 0, 'global_covered_institutions': totals['inclusive_union']}))
