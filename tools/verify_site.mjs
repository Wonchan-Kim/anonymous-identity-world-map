import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = name => fs.readFileSync(path.join(repo, name), 'utf8');
const json = name => JSON.parse(read(name));
const decode = s => s.replaceAll('&quot;', '"').replaceAll('&#x27;', "'").replaceAll('&lt;', '<').replaceAll('&gt;', '>').replaceAll('&amp;', '&');
const outer = read('index.html');
const inner = decode(outer.match(/srcdoc="([\s\S]*?)"><\/iframe>/)[1]);
const rows = JSON.parse(inner.match(/const currentResearchRows = (\{[^\n]*\});/)[1]);
const summary = json('data/global-research-summary.json');
const countries = json('data/country-research-results.json').countries;
const easy = json('data/germany-easyroam.json');
const release = json('data/research-release.json');
const countryByName = new Map(countries.map(c => [c.country, c]));
assert.equal(countries.length, 159);
assert.equal(countries.reduce((n, c) => n + c.universities, 0), 13115);
assert.equal(countries.reduce((n, c) => n + c.inclusive_union, 0), 3726);
assert.equal(countries.reduce((n, c) => n + c.classified_manual_universities, 0), 2239);
assert.equal(countries.reduce((n, c) => n + c.Android_onboarding_universities, 0), 2240);
assert.equal(countries.reduce((n, c) => n + c.without_verified_eligible_route, 0), 9389);
assert.equal(countries.reduce((n, c) => n + c.classified_guide_observation_records, 0), 2800);
assert.equal(summary.global_university_counts.inclusive_union, 3726);
assert.equal(release.release, '2026-12-17');
assert.equal(summary.compiled_on, release.release);
assert.deepEqual(summary.follow_up, release.follow_up);
assert.equal(summary.follow_up.document_login_required, 39);
assert.equal(summary.follow_up.portal_mentioned, 100);
assert.equal(summary.follow_up.eligible_union, 41);
assert.deepEqual(summary.classified_guide_observations.categories.map(x=>x.guide_observation_records), [1115,191,179,1315]);
for (const [mode, guides, institutions] of [['eduroam',1426,1327],['schoolWifi',1383,1269]]) {
  assert.equal(rows[mode].reduce((n,r)=>n+r.profileTotal,0),guides);
  assert.equal(rows[mode].reduce((n,r)=>n+r.guideFound,0),institutions);
}
assert.deepEqual(summary.public_guides,release.public_guides);
for(const [key,expected] of Object.entries({institutions:13115,with_guide:3105,eduroam:2022,campus:1482,both_networks:399})){
  assert.equal(countries.reduce((s,c)=>s+c.public_guides[key],0),expected);
  assert.equal(summary.public_guides[key],expected);
}
assert.equal(summary.public_guides.coverage_percent,23.68);
assert.equal(summary.public_guides.without_guide,10010);
assert.equal(summary.public_guides.unsuccessful_searches,968);
assert.deepEqual(summary.public_guides.primary_evidence,
  {classified_manual:2239,manual_unclassified:42,general:383,installer:441});
assert.equal(summary.global_university_counts.eligible_manual_including_holds_universities,2281);
assert.equal(summary.global_university_counts.eligible_identity_unclassified_only,30);
assert.equal(summary.global_university_counts.coverage_percent,28.41);
assert.equal(summary.cross_region_deduplication.inclusive_covered_overlap_removed,168);
assert.equal(summary.regions.reduce((n,r)=>n+r.inclusive_union,0)-168,release.eligible_union);
for (const [code,all,campus,android] of [['KR',106,95,103],['KZ',2,2,1],['TR',123,28,134],['US',867,562,812]]) {
  const c = countries.find(r=>r.country_code===code);
  assert.deepEqual([c.public_guides.with_guide,c.public_guides.campus,c.inclusive_union],[all,campus,android]);
}
const region = name => summary.regions.find(r=>r.region===name);
assert.equal(region('Oceania').universities,48);
assert.equal(region('Oceania').inclusive_union,33);
assert.equal(region('Africa').universities,1331);
assert.equal(region('Africa').inclusive_union,202);
assert.equal(region('Africa').manual_and_onboarding,33);
assert.equal(region('Africa').coverage_percent,15.18);
assert.equal(countries.filter(c=>c.regional_cohorts.includes('Africa')).length,52);
assert.deepEqual(Object.keys(summary.follow_up).sort(),['document_login_required','eligible_union','institutions','portal_mentioned']);
for(const [code,name,n,edu,campus,both] of [['AUS','Australia',40,37,23,20],['NZL','New Zealand',8,7,5,4]]){
  const country=countryByName.get(name);
  assert.deepEqual(country.public_guides,{institutions:n,with_guide:n,eduroam:edu,campus,both_networks:both});
  for(const [view,key] of [['eduroam','eduroam'],['schoolWifi','campus']]){
    const row=rows[view].find(r=>r.iso3===code);
    assert.equal(row.country,name);
    assert.equal(row.total,n);
    assert.equal(row.publicGuideInstitutions,country.public_guides[key]);
  }
}
assert.equal(countries.filter(c=>c.regional_cohorts.includes('Oceania')).reduce((s,c)=>s+c.classified_guide_observation_records,0),37);
assert.deepEqual(fs.readdirSync(path.join(repo,'research')).filter(f=>!f.startsWith('.')),['index.html']);
assert.deepEqual(fs.readdirSync(path.join(repo,'data')).filter(f=>!f.startsWith('.')).sort(),[
  'country-research-results.json','germany-easyroam.js','germany-easyroam.json',
  'global-research-summary.json','public-guide-coverage.csv','research-release.json'
]);
assert(!Object.hasOwn(summary, 'oceania') && !Object.hasOwn(release, 'oceania'));
for(const html of [outer,read('research/index.html'),read('securew2/index.html')]) {
  assert(!/[\uac00-\ud7a3]/u.test(html));
  assert(!/href="(?:\.\.\/)?research\/[^"#]+/.test(html));
  assert(html.includes('3,726') && html.includes('28.41%') && html.includes('3,105') && html.includes('23.68%'));
  assert(!html.includes('3,594') && !html.includes('27.50%'));
}
assert(!inner.includes('integrated 6 Dec 2026'));
for (const [mode, current] of Object.entries(rows)) {
  assert.equal(current.length, 159);
  assert.equal(current.reduce((n,r)=>n+r.identityHolds,0),54);
  assert.equal(new Set(current.map(r => r.iso3)).size, 159);
  for (const row of current) {
    const source = countryByName.get(row.country);
    assert(source, row.country);
    assert.equal(row.total, source.universities);
    assert.equal(row.guideFound + row.guideNotFound, row.total);
    assert.equal(row.explicitBlank + row.explicitValue + row.realIdentity + row.notSpecified, row.profileTotal);
    assert(row.guideFound <= source.classified_manual_universities);
    assert.equal(row.publicGuideInstitutions, source.public_guides[mode==='eduroam'?'eduroam':'campus']);
    assert.equal(row.allNetworkCovered, source.inclusive_union);
    assert.equal(row.allNetworkMissing, source.without_verified_eligible_route);
    assert.equal(row.appProfileUniversities, source.Android_onboarding_universities);
    assert.equal(row.easyroamProfiles, row.iso3 === 'DEU' ? 68 : 0);
    for (const n of [row.total, row.guideFound, row.profileTotal, row.appProfileUniversities]) assert(Number.isInteger(n) && n >= 0);
  }
}
assert.equal(easy.institutions.length, 68);
assert.equal(new Set(easy.institutions.map(r => r.institution_key)).size, 68);
assert.equal(easy.institutions.filter(r => r.included_in_current_onboarding_cohort).length, 68);
assert.equal(easy.institutions.filter(r => r.status === 'reconciliation_hold').length, 0);
const khsb = easy.institutions.find(row => row.institution_key === 'DE-0267');
assert.equal(khsb.included_in_current_onboarding_cohort, true);
assert.equal(khsb.reconciliation_status, 'resolved_included');
assert.equal(khsb.own_locally_authored_Android_steps_confirmed, false);
assert.equal(khsb.own_explicit_adoption_of_external_Android_instructions_confirmed, true);
assert(khsb.sources.some(source => source.url.includes('khsb-berlin.de/')));
assert(khsb.sources.some(source => source.url.includes('easyroamapp#installation_der_eduroam_profile_mit_der_easyroam_app_auf_android_10')));
assert.equal(countryByName.get('Germany').Android_onboarding_universities, 207);
assert.equal(countryByName.get('Germany').inclusive_union, 248);
assert.equal(easy.profile_field_presence_assessed, false);
assert.equal(easy.runtime_identity_transmission_tested, false);
for (const row of easy.institutions) {
  assert(row.sources.length > 0);
  assert.equal(row.manual_identity_category_from_easyroam, null);
  assert.equal(row.operational_connection_tested, false);
  for (const source of row.sources) assert(/^https?:\/\//.test(source.url));
}
const profile = read('securew2/index.html');
const parsedDatasets = text => JSON.parse(text.match(/const DATASETS = (\{[^\n]*\});/)[1]);
const ds = parsedDatasets(profile);
assert.deepEqual(ds.geteduroam.totals, { countries: 66, profiles: 3237, exists: 1264, missing: 1973, missing_pct: 60.95 });
assert.deepEqual(ds.cat.totals, { countries: 68, profiles: 1626, exists: 622, missing: 1004, missing_pct: 61.75 });
const sw = json('securew2/data/securew2.json');
assert.equal(sw.totals.profiles, 160);
assert.equal(sw.totals.exists, 15);
assert.equal(sw.totals.missing, 145);
// Compare configuration results against the prior published commit, not a
// freshly regenerated expectation. Only adoption presentation may change.
const prior = spawnSync('git', ['show', '0473c0a33ef9a58691dcce95e87bbe2a7769bde2:securew2/index.html'], { cwd: repo, encoding: 'utf8', maxBuffer: 8 * 1024 * 1024 });
if (prior.status === 0) assert.deepEqual(ds, parsedDatasets(prior.stdout));
for (const [name, expected] of Object.entries(release.profile_assets_sha256)) {
  const hash = crypto.createHash('sha256').update(fs.readFileSync(path.join(repo, name))).digest('hex');
  assert.equal(hash, expected, name);
}
for (const [name, text] of [['guide', inner], ['profile', profile], ['results', read('research/index.html')]]) {
  let scripts = 0;
  for (const match of text.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)) {
    if (!match[2].trim()) continue;
    const flags = match[1].includes('module') ? ['--check', '--input-type=module'] : ['--check'];
    const result = spawnSync(process.execPath, flags, { input: match[2], encoding: 'utf8' });
    assert.equal(result.status, 0, `${name} script ${scripts}: ${result.stderr}`);
    scripts++;
  }
}
for (const expected of ['World map', 'Globe', 'Risk index', 'summary-covered', 'summary-uncovered', 'summary-easyroam', 'current-four-category']) assert(inner.includes(expected));
for (const expected of ['btn-easyroam', 'easyroam-panel', 'reconciliation', 'renderEasyroam', 'germany-easyroam.js', 'profile-projection-controls']) assert(profile.includes(expected));
assert(!inner.includes('14 pending'));
assert(!outer.includes('africa-review-update'));
assert(!profile.includes('africa-review-update'));
assert(!inner.includes('Indonesia, Malaysia and Thailand review units'));
console.log(JSON.stringify({ valid: true, countries: 159, canonical_institutions: 13115, eligible_union: 3726, classified_guide_observations: 2800, easyroam_included: 68, easyroam_hold: 0, retained_profile_snapshots: 'unchanged', script_syntax: 'passed' }, null, 2));
