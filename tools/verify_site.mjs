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
assert.equal(countries.reduce((n, c) => n + c.inclusive_union, 0), 3713);
assert.equal(countries.reduce((n, c) => n + c.classified_manual_universities, 0), 2241);
assert.equal(countries.reduce((n, c) => n + c.Android_onboarding_universities, 0), 2240);
assert.equal(countries.reduce((n, c) => n + c.without_verified_eligible_route, 0), 9402);
assert.equal(countries.reduce((n, c) => n + c.classified_guide_observation_records, 0), 2784);
assert.equal(summary.global_university_counts.inclusive_union, 3713);
assert.equal(release.release, '2026-12-17');
assert.equal(summary.compiled_on, release.release);
assert.deepEqual(summary.follow_up, release.follow_up);
assert.equal(summary.follow_up.document_login_required, 39);
assert.equal(summary.follow_up.portal_mentioned, 100);
assert.equal(summary.follow_up.eligible_union, 41);
assert.deepEqual(summary.classified_guide_observations.categories.map(x=>x.guide_observation_records), [1295,1102,187,176,22,2]);
assert.deepEqual(summary.no_account_name,release.no_account_name);
const examples = summary.no_account_name;
assert.deepEqual([examples.procedures,examples.institutions,examples.matched_institutions],[198,183,352]);
assert.equal(summary.public_guides.method_only,1710);
assert.equal(summary.public_guides.guide_or_method,4814);
assert.equal(summary.global_university_counts.eligible_manual_and_onboarding,789);
for (const [mode, guides, institutions, shown, schools] of [['eduroam',1419,1327,158,156],['schoolWifi',1376,1266,40,38]]) {
  assert.equal(rows[mode].reduce((n,r)=>n+r.noAccountName,0),shown);
  assert.equal(rows[mode].reduce((n,r)=>n+r.exampleInstitutions,0),schools);
  assert.equal(rows[mode].reduce((n,r)=>n+r.profileTotal,0),guides);
  assert.equal(rows[mode].reduce((n,r)=>n+r.guideFound,0),institutions);
}
assert.deepEqual(summary.public_guides,release.public_guides);
for(const [key,expected] of Object.entries({institutions:13115,with_guide:3104,eduroam:2026,campus:1477,both_networks:399})){
  assert.equal(countries.reduce((s,c)=>s+c.public_guides[key],0),expected);
  assert.equal(summary.public_guides[key],expected);
}
assert.equal(summary.public_guides.coverage_percent,23.67);
assert.equal(summary.public_guides.without_guide,10011);
assert.equal(summary.public_guides.unsuccessful_searches,968);
assert.deepEqual(summary.public_guides.primary_evidence,
  {classified_manual:2241,manual_unclassified:21,general:397,installer:445});
assert.equal(summary.global_university_counts.eligible_manual_including_holds_universities,2262);
assert.equal(summary.global_university_counts.eligible_identity_unclassified_only,17);
assert.equal(summary.global_university_counts.coverage_percent,28.31);
assert.equal(summary.regions.length,6);
assert.equal(summary.regions.reduce((n,r)=>n+r.universities,0),13115);
assert.equal(summary.regions.reduce((n,r)=>n+r.inclusive_union,0),release.eligible_union);
for (const [code,all,campus,android] of [['KR',106,96,103],['KZ',2,2,1],['TR',123,28,134],['US',864,560,810]]) {
  const c = countries.find(r=>r.country_code===code);
  assert.deepEqual([c.public_guides.with_guide,c.public_guides.campus,c.inclusive_union],[all,campus,android]);
}
const region = name => summary.regions.find(r=>r.region===name);
assert.equal(region('Oceania').universities,48);
assert.equal(region('Oceania').inclusive_union,33);
assert.equal(region('Africa').universities,1331);
assert.equal(region('Africa').inclusive_union,201);
assert.equal(region('Africa').manual_and_onboarding,33);
assert.equal(region('Africa').coverage_percent,15.10);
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
assert.equal(countries.filter(c=>c.regional_cohorts.includes('Oceania')).reduce((s,c)=>s+c.classified_guide_observation_records,0),38);
assert.deepEqual(fs.readdirSync(path.join(repo,'research')).filter(f=>!f.startsWith('.')),['index.html']);
assert.deepEqual(fs.readdirSync(path.join(repo,'data')).filter(f=>!f.startsWith('.')).sort(),[
  'country-research-results.json','coverage-by-region.csv','germany-easyroam.js','germany-easyroam.json',
  'global-research-summary.json','guide-dispositions.csv','manual-instructions.csv',
  'network-comparison.csv','outer-identity-formats.csv','public-guide-coverage.csv','research-release.json'
]);
assert(!Object.hasOwn(summary, 'oceania') && !Object.hasOwn(release, 'oceania'));
for(const html of [outer,read('research/index.html'),read('securew2/index.html')]) {
  assert(!/[\uac00-\ud7a3]/u.test(html));
  assert(!/href="(?:\.\.\/)?research\/[^"#]+/.test(html));
  assert(html.includes('3,713') && html.includes('28.31%') && html.includes('3,104') && html.includes('23.67%'));
  assert(!/3,726|28\.41%|3,105|23\.68%|2,800|false positives?|false negatives?|true positives?|true negatives?|\.pcap(?:ng)?\b|file:\/\/\//i.test(html));
}
assert(!inner.includes('integrated 6 Dec 2026'));
for (const [mode, current] of Object.entries(rows)) {
  assert.equal(current.length, 159);
  assert.equal(current.reduce((n,r)=>n+r.identityHolds,0),21);
  assert.equal(new Set(current.map(r => r.iso3)).size, 159);
  for (const row of current) {
    const source = countryByName.get(row.country);
    assert(source, row.country);
    assert.equal(row.total, source.universities);
    assert.equal(row.guideFound + row.guideNotFound, row.total);
    assert.equal(row.explicitBlank + row.explicitValue + row.realIdentity + row.notSpecified + row.multipleOptions + row.freeChoice, row.profileTotal);
    assert(row.guideFound <= source.classified_manual_universities);
    assert(row.exampleInstitutions <= row.guideFound && row.noAccountName <= row.profileTotal);
    assert(row.personalValues <= row.explicitValue);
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
assert.deepEqual(ds.geteduroam.totals, { countries: 66, profiles: 3237, exists: 1265, missing: 1972, missing_pct: 60.92 });
assert.deepEqual(ds.cat.totals, { countries: 68, profiles: 1626, exists: 622, missing: 1004, missing_pct: 61.75 });
const sw = json('securew2/data/securew2.json');
assert.equal(sw.totals.profiles, 160);
assert.equal(sw.totals.exists, 15);
assert.equal(sw.totals.missing, 145);
// Only the audited French student profile changed in the archived collections.
const prior = spawnSync('git', ['show', 'ec931f59ed85a0548accc1def7579d02d9446383:securew2/index.html'], { cwd: repo, encoding: 'utf8', maxBuffer: 8 * 1024 * 1024 });
if (prior.status === 0) {
  const before = parsedDatasets(prior.stdout);
  const student = before.geteduroam.details.FR.filter(r => r.school === 'Université Gustave Eiffel' && r.profile === 'Étudiants');
  assert.equal(student.length,1);
  assert.equal(student[0].result,'NO');
  Object.assign(student[0], { result:'YES', label:'outer_identity_exists' });
  const fr = before.geteduroam.summary.find(c => c.country_code === 'FR');
  Object.assign(fr, { outer_identity_exists:165, outer_identity_not_exists:68,
    outer_identity_exists_pct:70.82, outer_identity_not_exists_pct:29.18 });
  before.geteduroam.totals = ds.geteduroam.totals;
  assert.deepEqual(ds,before);
}
for (const [name, dataset] of Object.entries({...ds,securew2:sw})) {
  const snapshot = summary.profile_field_snapshots.find(r => r.dataset.toLowerCase() === name);
  assert.equal(snapshot.profiles, dataset.totals.profiles);
  assert.equal(snapshot.exists, dataset.totals.exists);
  assert.equal(Object.values(snapshot.value_formats).reduce((a,b)=>a+b,0), snapshot.exists);
}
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
for (const expected of ['World map', 'Globe', 'Risk index', 'summary-covered', 'summary-uncovered', 'summary-easyroam', 'six-primary-instructions']) assert(inner.includes(expected));
for (const expected of ['btn-easyroam', 'easyroam-panel', 'reconciliation', 'renderEasyroam', 'germany-easyroam.js', 'profile-projection-controls']) assert(profile.includes(expected));
assert(!inner.includes('14 pending'));
assert(!outer.includes('africa-review-update'));
assert(!profile.includes('africa-review-update'));
assert(!inner.includes('Indonesia, Malaysia and Thailand review units'));
console.log(JSON.stringify({ valid: true, countries: 159, canonical_institutions: 13115, eligible_union: 3713, classified_guide_observations: 2784, easyroam_included: 68, easyroam_hold: 0, geteduroam_corrected: 1, script_syntax: 'passed' }, null, 2));
