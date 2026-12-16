"""Publish allowlisted aggregates from the saved, reconciled USRA research snapshot."""
from pathlib import Path
from collections import Counter, defaultdict
import hashlib
from reconcile_release import reconcile, publish_review
from africa_summary import write_africa_summary
from oceania_release import integrate
import html
import json
import re
import sys
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parents[1]
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO.parents[1]
BRIEF = ROOT / 'research_work/global_results_briefing_2026-12-06'
BASE_DATE = '2026-12-14'
DATE = '2026-12-16'
CATS = ['explicit_blank', 'explicit_value', 'same_as_identity', 'not_mentioned']

def read(path):
    return json.loads(Path(path).read_text())

def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')

def write_json(name, value):
    (REPO / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')

summary = read(BRIEF / 'summary.json')
countries = read(BRIEF / 'country_results.json')['countries']
assert read(BRIEF / 'validation.json')['valid']
universities, observations, sample = reconcile(ROOT / 'research_work', summary, countries, CATS, BASE_DATE)
publish_review(ROOT / 'research_work', REPO, sample)
write_africa_summary(ROOT / 'research_work', REPO, countries, summary, sample[1], BASE_DATE)
totals = integrate(ROOT, REPO, DATE, summary, countries, universities, observations, CATS)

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
inner = re.sub(r'integrated (?:6|12|14) Dec 2026', 'integrated 16 Dec 2026', html.unescape(frame[1]).replace('157 saved country/territory cohorts','159 saved country/territory cohorts'))
iso = dict(re.findall(r'\b([A-Z]{2}): "([A-Z]{3})"', (REPO / 'tools/build_research_overrides.mjs').read_text()))
iso.update(dict(zip(
    'AF BH BD BT BN KH TL HK IN ID IR IQ JP JO KW LA LB MO MY MV MN MM NP KP OM PS SG KR LK SY TW TH TM AE UZ VN YE'.split(),
    'AFG BHR BGD BTN BRN KHM TLS HKG IND IDN IRN IRQ JPN JOR KWT LAO LBN MAC MYS MDV MNG MMR NPL PRK OMN PSE SGP KOR LKA SYR TWN THA TKM ARE UZB VNM YEM'.split())))

iso.update(AU='AUS', NZ='NZL')
reference_cache = {}
def resolved(reference):
    filename = reference['file']
    if filename not in reference_cache:
        reference_cache[filename] = read(ROOT / filename)
    value = reference_cache[filename]
    for part in reference['json_pointer'].strip('/').split('/'):
        part = part.replace('~1', '/').replace('~0', '~')
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value

by_view = defaultdict(list)
for obs in observations:
    views = obs['network_views']
    if views is None:
        # Africa keeps one institution-level record in the global inventory.
        # A combined guide is displayed in each documented network view.
        raw = resolved(obs['source_reference'])
        networks = raw.get('network_names') or ([raw['network']] if raw.get('network') else [])
        kind = raw.get('route_type', '')
        views = []
        if any('eduroam' in n.lower() for n in networks) or kind.startswith(('eduroam_', 'combined_eduroam_')):
            views.append('eduroam')
        if any('eduroam' not in n.lower() for n in networks) or re.match(r'^(school_wifi_|campus_|combined_eduroam_)', kind):
            views.append('school_wifi')
        assert views, obs['observation_id']
    for view in views:
        assert view in ['eduroam', 'school_wifi']
        by_view[(obs['country'], view)].append(obs)

holds = Counter(u['country'] for u in universities if u['eligible_identity_unclassified'])
map_rows = {'eduroam': [], 'schoolWifi': []}
for c in countries:
    assert c['country_code'] in iso, c
    for mode, view in [('eduroam', 'eduroam'), ('schoolWifi', 'school_wifi')]:
        records = by_view[(c['country'], view)]
        counts = Counter(o['category'] for o in records)
        keys = {key for o in records for key in o['covered_global_keys']}
        assert len(keys) <= c['classified_manual_universities']
        row = dict(iso3=iso[c['country_code']], country=c['country'], total=c['universities'],
                   guideFound=len(keys), guideNotFound=c['universities'] - len(keys),
                   profileTotal=len(records), explicitBlank=counts['explicit_blank'],
                   explicitValue=counts['explicit_value'], realIdentity=counts['same_as_identity'],
                   notSpecified=counts['not_mentioned'],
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
      completed: row.total, pending: 0, guideUnclear: 0,
      anonymousValue: 0, fieldShown: 0, needsReview: 0, notApplicable: 0, unclear: 0,
      credentialRequired: 0, credentialInAnonymousIdentity: 0, securew2Profiles: 0,
      anonymousShare: row.profileTotal ? row.explicitValue / row.profileTotal : 0,
      reviewComplete: true, identityUnit: "guide records", taxonomy: "current-four-category",
      reviewedOn: "2026-12-16",
      methodNote: "Saved research integrated 16 December 2026; original review dates vary. The pie counts classified Android EAP guide observations for this network, not universities or distinct PDFs. Coverage uses unique frozen-roster institutions. Not mentioned requires an inspected, eligible guide; absent, inaccessible and unclassified sources are excluded. Android onboarding, identity holds and the combined coverage cards are countrywide across both networks and must not be added to either pie. Combined guides can appear in both network views. easyroam is an onboarding subset, not a manual identity or XML result. Public-guide evidence is not a participation census or a runtime transmission test."
    });
  }
  // END GENERATED GLOBAL RESEARCH DATA'''
if '// BEGIN GENERATED GLOBAL RESEARCH DATA' in inner:
    inner = re.sub(r'  // BEGIN GENERATED GLOBAL RESEARCH DATA[\s\S]*?// END GENERATED GLOBAL RESEARCH DATA', lambda _: block, inner, count=1)
else:
    inner = re.sub(r'  const mapData = [\s\S]*?// END GENERATED CURRENT RESEARCH OVERRIDES', lambda _: block, inner, count=1)
assert '// BEGIN GENERATED GLOBAL RESEARCH DATA' in inner
inner = inner.replace('University Wi-Fi guidance</h2>', 'Android Wi-Fi guidance</h2>')
inner = inner.replace('<span>Explicit anonymous share</span>', '<span>Explicit value share · guide records</span>')
inner = inner.replace('<span>No valid guide</span>', '<span>No classified guide · this network</span>')
inner = inner.replace('<div><strong id="summary-guide-unclear"></strong><span>Guide inconclusive</span></div>',
                      '<div><strong id="summary-guide-unclear"></strong><span>Identity holds · all networks</span></div>')
inner = inner.replace('<span>CAT/app/profile universities</span>', '<span>Android onboarding · all networks</span>')
inner = inner.replace('<span>easyroam profile</span>', '<span>easyroam institutions · Germany subset</span>')
inner = re.sub(r'\s*<div class="platform-summary"><strong id="summary-securew2"></strong><span>SecureW2 profile</span></div>', '', inner)
if 'id="summary-covered"' not in inner:
    inner = inner.replace('<div class="viz-grid country-summary">', '<div class="viz-grid country-summary">\n      <div><strong id="summary-covered"></strong><span>Any eligible route · all networks</span></div>\n      <div><strong id="summary-uncovered"></strong><span>No verified eligible route · all networks</span></div>')
inner = re.sub(r'    status.textContent = [\s\S]*?;\n\n    drawPie', '    status.textContent = `${row.publicGuideInstitutions} of ${row.total} institutions with public guidance on this network across all platforms · 16 Dec 2026`;\n\n    drawPie', inner, count=1)
inner = re.sub(r'root.querySelector\("#guide-found-label"\).textContent = [^;]*;', 'root.querySelector("#guide-found-label").textContent = "Classified manual institutions · this network";', inner)
inner = re.sub(r'root.querySelector\("#coverage-rate-label"\).textContent = [^;]*;', 'root.querySelector("#coverage-rate-label").textContent = "Classified manual coverage · this network";', inner)
inner = inner.replace('root.querySelector("#summary-guide-unclear").textContent = row.guideUnclear;', 'root.querySelector("#summary-guide-unclear").textContent = row.identityHolds;\n    root.querySelector("#summary-covered").textContent = `${row.allNetworkCovered} / ${row.total}`;\n    root.querySelector("#summary-uncovered").textContent = row.allNetworkMissing;')
inner = re.sub(r'    root.querySelector\("#summary-securew2"\)[^\n]*\n', '', inner)
inner = inner.replace('element.hidden = activeMode !== "eduroam";', 'element.hidden = row.iso3 !== "DEU";')
inner = inner.replace('const review = row.reviewComplete ? "Dataset complete" : `${row.completed}/${row.total} reviewed`;', 'const review = `${row.total} frozen-roster institutions · integrated 16 Dec 2026`;')
inner = inner.replace('Explicit anonymous share: ${rateLabel(row)}', 'Explicit value share: ${rateLabel(row)}')
inner = inner.replace(': "No guide evidence";', ': "No classified guide";')
inner = inner.replace('description: "eduroam · public university setup guidance"', 'description: "eduroam · classified Android EAP guide records · 159 saved country/territory cohorts"')
inner = inner.replace('description: "University-owned Wi-Fi · public setup guidance"', 'description: "University-owned Wi-Fi · classified Android EAP guide records · 159 saved country/territory cohorts"')
inner = inner.replace('label: "Explicit value", color: "var(--privacy-review)"', 'label: "Explicit value", color: "var(--privacy-review)"')
# Keep the established instruction-tier coloring. Explain the four-category
# coding without promising that all explicit values are anonymous or safe.
about = '''  <dialog class="card about-dialog" id="about-data" aria-labelledby="about-title">
    <div class="dialog-header"><h3 id="about-title">About this data</h3><button class="btn btn-ghost" type="button" onclick="this.closest('dialog').close()">Close</button></div>
    <h4>Saved research, integrated 16 December 2026</h4>
    <p>The study covers 13,115 roster entries across 159 countries and territories, including Australia and New Zealand. We found public connection or installation guidance for 3,100 entries. The charts below use the subset with classified Android procedures.</p>
    <h4>Four guide categories</h4>
    <p>Explicit blank: the inspected guide directs or explicitly permits a blank field. Explicit value: it supplies a distinct value or rule. Same as Identity: it explicitly reuses the normal Identity value. Not mentioned: an inspected eligible EAP guide gives no value instruction; a field shown without an instruction is included here. Missing guides, access errors, credential gates and classification holds never become Not mentioned.</p>
    <h4>Counts and overlap</h4>
    <p>Pies count saved classified guide observations, not unique PDFs or universities. Asia/Europe use procedure families, the Americas use network-route observations, Africa retains per-institution manual records and Oceania counts distinct procedures. A combined guide can appear in both network views. Country coverage counts distinct institutions; countrywide onboarding and combined coverage are separate from the selected network pie. 2,800 global observations cannot be reconstructed by adding both network views.</p>
    <h4>Apps, profiles and easyroam</h4>
    <p>CAT, geteduroam, SecureW2 and other Android onboarding evidence are recorded separately from manual identity instructions. Germany easyroam is separately displayed: All 68 saved institutions are included in the effective onboarding cohort. The KHSB Berlin hold was resolved by rereading the university original and its linked DFN Android instructions on 6 December 2026. These 68 are already inside Germany and global onboarding totals. Adoption does not establish a downloaded XML field or runtime identity behavior.</p>
    <h4>Reading the map</h4>
    <p>The existing colors show the highest classified instruction tier observed: identifying instruction red, explicit value requiring interpretation orange, explicit blank yellow, confirmed anonymous instruction blue, unknown grey. The 0–100 key is a tier legend, not a measured probability or weighted population score. No guide evidence and no country dataset remain distinct. Hatching denotes an unfinished saved review. The colors describe documentation signals; runtime transmission was not tested.</p>
    <h4>Eligibility</h4><p>Official university Android EAP setup evidence, including Android identified from device context. Captive portals, PSK and non-EAP cases are excluded. The eduroam view is a public-guide sample, not a participation census.</p>
  </dialog>'''
inner = re.sub(r'  <dialog class="card about-dialog"[\s\S]*?</dialog>', lambda _: about, inner, count=1)
inner = inner.replace('Country color reflects the highest-risk classified instruction observed (red &gt; orange &gt; yellow &gt; blue). This summarizes reviewed guidance, not measured runtime identity transmission.', 'Country color shows the highest documented instruction tier (red &gt; orange &gt; yellow &gt; blue). The 0–100 key is a tier legend, not a measured probability; runtime identity transmission was not tested.')
updated_outer = outer[:frame.start(1)] + html.escape(inner, quote=True) + outer[frame.end(1):]
banner = '''<section id="global-review-update" style="margin:0 0 .8rem;font:14px/1.5 system-ui">
  <strong>Global research · 16 Dec 2026</strong> — 159 countries and territories · 13,115 roster entries · 3,100 with public guides (23.64%).
  <span>3,733 with an eligible Android route (28.46%) · 2,239 with classified instructions · 2,800 classified procedures.</span><br>
  <a href="research/oceania/">Australia &amp; New Zealand · 48 universities</a> · <a href="research/">Global results &amp; country counts</a> · <a href="research/recheck-365/">365-school review (한국어)</a> · <a href="research/africa-134/">Africa review · 134 schools (한국어)</a> · <a href="securew2/">CAT / geteduroam / SecureW2 profiles</a> · <a href="securew2/#easyroam">easyroam · 68 included institutions · no pending holds</a>
</section>'''
updated_outer = re.sub(r'<p id="africa-review-update"[\s\S]*?</p>', lambda _: banner, updated_outer, count=1)
updated_outer = re.sub(r'<section id="global-review-update"[\s\S]*?</section>', lambda _: banner, updated_outer, count=1)
guide_path.write_text(updated_outer)

# The original configuration snapshots stay byte-for-byte unchanged. easyroam
# is a separate adoption view and never receives a fabricated YES/NO result.
profile_path = REPO / 'securew2/index.html'
profile = profile_path.read_text()
profile_banner = '''<p id="global-review-update" class="note" style="margin:0 24px 16px">Global guide research · 16 Dec 2026 · 159 countries and territories · 13,115 roster entries · 3,100 with public guides (23.64%). 3,733 with an eligible Android route (28.46%). <a href="../research/oceania/">Australia &amp; New Zealand</a> · <a href="../index.html">Guide map</a> · <a href="../research/">Global results &amp; country counts</a> · <a href="../research/recheck-365/">365-school review (한국어)</a> · <a href="../research/africa-134/">Africa review · 134 schools (한국어)</a> · <a href="#easyroam" onclick="setDataset('easyroam');return false">Separate easyroam adoption view</a>. Manual guides, onboarding institutions and the retained configuration snapshots below have different units.</p>'''
profile = re.sub(r'<p id="(?:africa-review-update|global-review-update)"[\s\S]*?</p>', lambda _: profile_banner, profile, count=1)
if 'id="btn-easyroam"' not in profile:
    profile = profile.replace('<button id="btn-securew2" onclick="setDataset(\'securew2\')">SecureW2</button>', '<button id="btn-securew2" onclick="setDataset(\'securew2\')">SecureW2</button>\n    <button id="btn-easyroam" onclick="setDataset(\'easyroam\')">easyroam · Germany</button>')
    profile = profile.replace('<div class="tabs">\n    <button id="btn-flat"', '<div class="tabs" id="profile-projection-controls">\n    <button id="btn-flat"')
    profile = profile.replace('<div class="cards">', '<div class="cards" id="profile-cards">', 1)
    profile = profile.replace('<div class="section">', '<div class="section" id="profile-details">', 1)
    panel = '''
  <section id="easyroam-panel" hidden aria-labelledby="easyroam-title" style="padding:0 24px 32px">
    <h2 id="easyroam-title">Germany · easyroam adoption evidence</h2>
    <p class="note">Certificate-based Android onboarding is recorded separately from manual Anonymous identity instructions and downloaded profile-field results. These institutions are already included in the global Android onboarding count. Public adoption evidence does not establish profile entitlement or a tested connection.</p>
    <div class="cards" style="padding:16px 0">
      <div class="card"><div class="label">Included institutions</div><div class="value" id="easyroam-included"></div></div>
      <div class="card"><div class="label">Saved adoption records</div><div class="value" id="easyroam-saved"></div></div>
      <div class="card"><div class="label">Reconciliation holds · excluded</div><div class="value" id="easyroam-holds"></div></div>
      <div class="card"><div class="label">XML field / runtime result</div><div class="value" style="font-size:20px">Not assessed</div></div>
    </div>
    <p class="note">Integrated 6 December 2026 from saved evidence. The 23 November separate audit contained 61 institution records; the effective ledger, later additions and the 6 December KHSB source recheck establish 68 included institutions. All saved adoption records are now included; no reconciliation holds remain. <a href="../data/germany-easyroam.json">Download adoption evidence</a> · <a href="https://doku.tid.dfn.de/de:eduroam:anleitungen:easyroamapp" target="_blank" rel="noopener">DFN Android instructions</a></p>
    <label for="easyroam-search">Find an institution</label>
    <input id="easyroam-search" type="search" placeholder="Search institution or evidence..." oninput="renderEasyroam()" style="display:block;margin:8px 0 16px;padding:10px;width:min(100%,480px);box-sizing:border-box">
    <p class="note" id="easyroam-result-count" aria-live="polite"></p>
    <div style="overflow-x:auto"><table><thead><tr><th>Institution</th><th>Coverage status</th><th>Evidence</th></tr></thead><tbody id="easyroam-table"></tbody></table></div>
  </section>
'''
    profile = profile.replace('<script src="data/securew2.js"></script>', panel + '\n<script src="../data/germany-easyroam.js"></script>\n<script src="data/securew2.js"></script>')
    profile = profile.replace('  </style>', '    [hidden] { display:none !important; }\n  </style>', 1)
    profile = profile.replace('function setDataset(name) {', '''function renderEasyroam() {
  const query = document.getElementById("easyroam-search").value.toLocaleLowerCase().trim();
  const rows = EASYROAM.institutions.filter(row => `${row.institution} ${row.evidence_type}`.toLocaleLowerCase().includes(query));
  document.getElementById("easyroam-included").textContent = fmt(EASYROAM.included_in_current_onboarding_cohort);
  document.getElementById("easyroam-saved").textContent = fmt(EASYROAM.saved_institution_records);
  document.getElementById("easyroam-holds").textContent = fmt(EASYROAM.reconciliation_holds);
  document.getElementById("easyroam-result-count").textContent = `${rows.length} of ${EASYROAM.saved_institution_records} saved institution records`;
  document.getElementById("easyroam-table").innerHTML = rows.map(row => `<tr><td>${escapeHtml(row.institution)}</td><td>${row.included_in_current_onboarding_cohort ? "Included" : "Reconciliation hold · excluded"}<br><small>${escapeHtml(row.note)}</small></td><td>${escapeHtml(row.evidence_type)}<br>${row.sources.map(source => `<a href="${escapeHtml(source.url)}" target="_blank" rel="noopener">${escapeHtml(source.label)}</a>`).join(" · ")}</td></tr>`).join("");
}

function setDataset(name) {
  const adoption = name === "easyroam";
  for (const id of ["profile-projection-controls", "profile-cards", "map", "profile-details"]) document.getElementById(id).hidden = adoption;
  document.getElementById("easyroam-panel").hidden = !adoption;
  document.getElementById("btn-easyroam").classList.toggle("active", adoption);''', 1)
    profile = profile.replace('  const ds = DATASETS[name];', '''  if (adoption) {
    document.getElementById("dataset-note").textContent = "Germany easyroam exception: institution-specific adoption plus public DFN Android support. No Anonymous identity value or XML field-presence result is inferred.";
    renderEasyroam();
    return;
  }
  const ds = DATASETS[name];''', 1)
    profile = profile.replace('function renderMap() {', 'function renderMap() {\n  if (currentDataset === "easyroam") return;', 1)
    profile = profile.replace('["geteduroam", "cat", "securew2"].includes', '["geteduroam", "cat", "securew2", "easyroam"].includes')
    profile = profile.replace('setDataset(["geteduroam", "cat", "securew2", "easyroam"].includes', 'window.addEventListener("hashchange", () => { if (["geteduroam", "cat", "securew2", "easyroam"].includes(location.hash.slice(1))) setDataset(location.hash.slice(1)); });\nsetDataset(["geteduroam", "cat", "securew2", "easyroam"].includes')
profile_path.write_text(profile)

# Keep the adoption tab's heading and instructions consistent with its unit.
profile = profile.replace('<div class="subtitle">', '<div class="subtitle" id="profile-explanation">', 1)
if 'document.getElementById("profile-explanation").hidden' not in profile:
    profile = profile.replace('  const adoption = name === "easyroam";', '  const adoption = name === "easyroam";\n  document.getElementById("profile-explanation").hidden = adoption;\n  document.querySelector("h1").textContent = adoption ? "Germany easyroam · institution adoption evidence" : "eduroam Android Profile Outer Identity Map";', 1)
# Refresh the adoption note on existing releases as well as first builds.
profile = re.sub(r'<p class="note"(?: id="easyroam-review-note")?>Integrated 6 December 2026 from saved evidence\.[\s\S]*?</p>', '<p class="note" id="easyroam-review-note">Integrated 6 December 2026. The earlier separate audit contained 61 institution records. Later evidence and the KHSB original-source recheck establish 68 included institutions, with no remaining reconciliation holds. KHSB explicitly adopts the linked DFN Android instructions; this is not counted as a locally authored Android manual or an XML result. <a href="../data/germany-easyroam.json">Download adoption evidence</a> · <a href="https://www.khsb-berlin.de/hochschule/service/digitale-tools-und-it/digitale-tools-und-anleitungen/wlan-eduroam.html" target="_blank" rel="noopener">KHSB original</a> · <a href="https://doku.tid.dfn.de/de:eduroam:anleitungen:easyroamapp" target="_blank" rel="noopener">DFN Android instructions</a></p>', profile, count=1)
profile_path.write_text(profile)

# A compact, downloadable public results page shared by both existing sites.
research_dir = REPO / 'research'
research_dir.mkdir(exist_ok=True)
country_rows = '\n'.join('<tr data-country="' + html.escape(c['country'].casefold(), quote=True) + '">' + ''.join('<td>' + html.escape(str(v)) + '</td>' for v in [c['country'], f"{c['universities']:,}", f"{c['public_guides']['with_guide']:,}", f"{c['classified_manual_universities']:,}", f"{c['Android_onboarding_universities']:,}", f"{c['inclusive_union']:,}", f"{c['without_verified_eligible_route']:,}", str(c['coverage_percent']) + '%']) + '</tr>' for c in countries)
region_rows = ''.join('<tr>' + ''.join('<td>' + html.escape(str(v)) + '</td>' for v in [r['region'], r['universities'], r['classified_manual_universities'], r['Android_onboarding_universities'], r['inclusive_union'], r['without_verified_eligible_route']]) + '</tr>' for r in summary['regions'])
report = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Global Android Wi-Fi research results</title><style>
:root{color-scheme:light dark;font:16px/1.6 system-ui}body{max-width:1180px;margin:auto;padding:24px}a{color:light-dark(#1d4ed8,#93c5fd)}h1{line-height:1.2}nav{display:flex;gap:20px;flex-wrap:wrap}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(175px,1fr));gap:14px;margin:24px 0}.card{padding:18px;border:1px solid #9996;border-radius:12px}.card strong{display:block;font-size:30px}.muted,small{opacity:.78}.table-wrap{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:10px;border-bottom:1px solid #9995;text-align:right}th:first-child,td:first-child{text-align:left}th{white-space:nowrap}input{font:inherit;padding:10px;margin:12px 0;width:min(420px,90%)}[hidden]{display:none!important}</style></head><body>
<nav><a href="../">Guide map</a><a href="../securew2/">Profile maps</a><a href="../securew2/#easyroam">Separate easyroam view</a></nav>
<h1>Global Android Wi-Fi research results</h1><p class="muted">Updated 16 December 2026. The sample covers 159 countries and territories. Review dates vary by institution.</p>
<div class="cards"><div class="card"><strong>13,115</strong>Roster entries<br><small>159 countries and territories</small></div><div class="card"><strong>3,100</strong>Public guides<br><small>23.64% · all platforms</small></div><div class="card"><strong>3,733</strong>Eligible Android route<br><small>28.46% · unique union</small></div><div class="card"><strong>2,239</strong>Classified manual institutions</div><div class="card"><strong>2,240</strong>Android onboarding institutions</div><div class="card"><strong>9,382</strong>No verified Android route<br><small>No claim that Wi-Fi is absent</small></div></div>
<h2><a href="oceania/">Australia and New Zealand</a></h2>
<p>We found public instructions at all 48 universities. Of the 96 university and network pairs, 44 had eduroam guides and 28 had campus guides. The <a href="oceania/">Oceania review</a> compares these findings with the June crawler and subsequent review. Forty classified pairs represent 37 distinct Android procedures because one Adelaide procedure covers both networks and both predecessor institutions.</p>
<h2>Public guides and Android coverage</h2>
<p>Public guides include manual steps, device-neutral connection instructions and app or profile setup. We found eduroam guides at 2,022 institutions, campus guides at 1,477 and both at 399. Android coverage also includes verified onboarding routes without published guides. These groups overlap. <a href="../data/public-guide-coverage.csv">Download guide counts by country (CSV)</a>.</p>
<h2>Earlier follow-ups through 14 December</h2>
<p>The China and global follow-ups added 106 institutions with an eligible route and 81 classified guide observations. Each institution counts once toward global coverage, even when it offers several ways to connect.</p>
<p>Of the 2,299 institutions selected for follow-up, 41 had an eligible route. Reviewers also recorded 100 institutions with captive portal evidence and 39 with restricted documents. These groups can overlap.</p>
<h2>Follow-up on public guides</h2>
<p>Of 365 institutions, 105 needed additional checks. We found other official material for all 105 and resolved 33 cases. In total, we checked the selected material for 293 institutions and could verify only part of it for 72. One Thai university documented a web sign-in, bringing the portal count above to 100. No additional Android setup route qualified. <a href="recheck-365/">Search the 365 institutions (한국어)</a>.</p>
<p>In Africa, we reviewed 134 institutions in 34 countries, including 17 from the group of 105. We checked the selected materials at 21, obtained partial evidence at 67 and could not verify relevant source text at 46. The review added no eligible routes. Across 52 African countries, 202 of 1,331 institutions have an eligible route (15.18%). The 57 manual and 178 onboarding institutions overlap at 33 schools. <a href="africa-134/">Browse the Africa review (한국어)</a> · <a href="../data/africa-review-summary.json">Africa summary JSON</a>.</p>
<h2>How to read these counts</h2><p>2,288 institutions have an eligible manual Android guide and 2,240 have Android onboarding. The two groups share 795 institutions, giving 3,733 in total. For 37 institutions the only eligible route is a manual guide awaiting identity classification. They count toward coverage and stay outside the category charts.</p>
<p>Of 2,800 classified observations, 1,115 direct or allow a blank field, 191 specify a separate value, 179 reuse Identity and 1,315 give no instruction. The units vary by region. Asia and Europe track procedure families, the Americas track network routes Africa retains institution-level records and Oceania counts distinct procedures. A guide covering both networks appears in both map views but counts once in this total. The review excludes captive portals, shared keys and other non-EAP connections.</p>
<h2>easyroam is separate</h2><p>Germany has <strong>68 easyroam institutions included in the effective onboarding cohort</strong>, already inside its 207 onboarding institutions and the global 2,240. All 68 saved adoption records are included. The KHSB Berlin hold was resolved on 6 December 2026 using the university original and its explicitly adopted DFN Android instructions. These are institution adoption records, not XML field-presence results or runtime identity tests. <a href="../securew2/#easyroam">Browse institutions and sources</a>.</p>
<h2>Configuration snapshots</h2><p>The retained profile samples are separate: geteduroam 3,237 observations (1,264 field present, 1,973 missing); CAT 1,626 (622 present, 1,004 missing); SecureW2 160 (15 present, 145 missing). An explicit empty element counts as present. Missing does not prove real-identity transmission. Samples overlap and must not be summed as institutions.</p>
<h2>Regional cohorts</h2><p class="muted">Regional rows retain overlaps. The global total removes 583 duplicated roster units across nine Asia/Europe countries and 143 identical guide-observation copies. Regional rows must not be added directly.</p>
<div class="table-wrap"><table><thead><tr><th>Cohort</th><th>Roster</th><th>Classified manual</th><th>Onboarding</th><th>Eligible union</th><th>No eligible evidence</th></tr></thead><tbody>REGION_ROWS</tbody></table></div>
<h2>Country and territory results</h2><label for="country-search">Find a country or territory</label><br><input id="country-search" type="search" placeholder="Search saved cohorts"><p id="country-count" class="muted" aria-live="polite">159 cohorts</p>
<div class="table-wrap"><table><thead><tr><th>Country / territory</th><th>Roster</th><th>Public guides</th><th>Classified manual</th><th>Onboarding</th><th>Eligible union</th><th>No eligible evidence</th><th>Android coverage</th></tr></thead><tbody id="country-results">COUNTRY_ROWS</tbody></table></div>
<h2>Scope and downloads</h2><p>The cohort is the saved project sampling frame, not every world university or a current census. The <a href="oceania/">Oceania supplement</a> includes both network reviews, public sources and comparison tables. Coverage records available evidence, not Wi-Fi availability or tested security.</p>
<p><a href="../data/global-research-summary.json">Global summary JSON</a> · <a href="../data/country-research-results.json">159 country results JSON</a> · <a href="../data/germany-easyroam.json">easyroam evidence JSON</a></p>
<script>document.getElementById('country-search').addEventListener('input',event=>{let count=0;for(const row of document.querySelectorAll('#country-results tr')){row.hidden=!row.dataset.country.includes(event.target.value.toLocaleLowerCase().trim());if(!row.hidden)count++;}document.getElementById('country-count').textContent=count+' of 159 cohorts';});</script></body></html>
'''.replace('REGION_ROWS', region_rows).replace('COUNTRY_ROWS', country_rows)
(research_dir / 'index.html').write_text(report)

write_json('data/research-release.json', {
    'release': DATE, 'countries': len(countries), 'roster_institutions':len(universities),
    'eligible_union': totals['inclusive_union'], 'classified_guide_records': len(observations),
    'public_guides':summary['public_guides'], 'oceania':'research/oceania/',
    'easyroam_included_institutions': 68, 'easyroam_reconciliation_holds': 0,
    'sources_are_saved_research': True, 'follow_up': summary['follow_up'],
    'profile_assets_sha256': {str(p.relative_to(REPO)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((REPO / 'securew2/data').glob('*')) if p.is_file()},
})
print(json.dumps({'published_country_rows_per_network': len(countries), 'manual_observations': len(observations), 'easyroam_included': 68, 'easyroam_hold': 0, 'global_covered_institutions': totals['inclusive_union']}))
