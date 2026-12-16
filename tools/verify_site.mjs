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
assert.equal(countries.reduce((n, c) => n + c.inclusive_union, 0), 3733);
assert.equal(countries.reduce((n, c) => n + c.classified_manual_universities, 0), 2239);
assert.equal(countries.reduce((n, c) => n + c.Android_onboarding_universities, 0), 2240);
assert.equal(countries.reduce((n, c) => n + c.without_verified_eligible_route, 0), 9382);
assert.equal(countries.reduce((n, c) => n + c.classified_guide_observation_records, 0), 2800);
assert.equal(summary.global_university_counts.inclusive_union, 3733);
assert.equal(release.release, '2026-12-16');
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
const oz = json('data/oceania-review.json');
assert.equal(oz.date,release.release);
assert.equal(oz.decisions.length,96);
assert.equal(new Set(oz.decisions.map(r=>[r.institution,r.network].join('|'))).size,96);
assert.equal(oz.decisions.filter(r=>r.identity && r.identity!=='unresolved').length,40);
assert.equal(oz.decisions.filter(r=>r.provisional).length,10);
for(const row of oz.decisions){
  const u=new URL(row.url);
  assert(u.protocol==='https:' && !u.username && !u.password);
  assert(![...u.searchParams.keys()].some(k=>/^(auth|token|state|key|access_token|signature|session|password|api_key|user|nonce|redirect)$/i.test(k)));
}
for(const record of oz.rates){
  const chosen=oz.decisions.filter(x=>(record.group==='Oceania'||x.country===record.group)
    && (record.scope==='pairs'||record.scope==='institution'||x.network===(record.scope==='campus'?'school_wifi':record.scope)));
  let cases=chosen;
  if(record.scope==='institution'){
    cases=Array.from(new Set(chosen.map(x=>x.institution)),i=>{
      const school=chosen.filter(x=>x.institution===i);
      assert.equal(school.length,2);
      return Object.fromEntries(['reference','reviewed','raw'].map(k=>[k,Math.max(...school.map(x=>x[k]))]));
    });
  }
  const cells={TP:0,FP:0,FN:0,TN:0};
  for(const x of cases) cells[x[record.stage] ? (x.reference?'TP':'FP') : (x.reference?'FN':'TN')]++;
  for(const k of Object.keys(cells)) assert.equal(cells[k],record[k]);
  assert.equal(cases.length,record.n);
  assert.equal(record.FPR_pct,cells.FP+cells.TN?Number((100*cells.FP/(cells.FP+cells.TN)).toFixed(2)):null);
}
assert.deepEqual(summary.public_guides,release.public_guides);
for(const [key,expected] of Object.entries({institutions:13115,with_guide:3100,eduroam:2022,campus:1477,both_networks:399})){
  assert.equal(countries.reduce((s,c)=>s+c.public_guides[key],0),expected);
  assert.equal(summary.public_guides[key],expected);
}
assert.equal(summary.oceania.classified_procedures,37);
for(const [code,name,n] of [['AUS','Australia',40],['NZL','New Zealand',8]]){
  for(const [view,key] of [['eduroam','eduroam'],['schoolWifi','campus']]){
    const row=rows[view].find(r=>r.iso3===code);
    assert.equal(row.country,name);
    assert.equal(row.total,n);
    assert.equal(row.publicGuideInstitutions,countryByName.get(name).public_guides[key]);
  }
}
const review=read('research/recheck-365/index.html');
const records=JSON.parse(review.split('id="data">')[1].split('</script>')[0]);
assert.equal(new Set(records.map(r=>r.k)).size,365);
assert.equal(records.length,365);
for(const [status,n] of Object.entries({verified:293,partial:72,blocked:0})) {
  assert.equal(records.filter(r=>r.s===status).length,n);
}
assert.equal(records.reduce((n,r)=>n+r.p,0),8566);
assert.equal(records.reduce((n,r)=>n+r.m,0),1290);
assert.equal(records.filter(r=>r.p+r.m>0).length,254);
assert.equal(records.filter(r=>r.t.includes('문서 로그인 필요')).length,1);
assert(records.every(r=>r.u.every(u=>['http:','https:'].includes(new URL(u).protocol))));
assert(!review.includes('research_work/') && !review.includes('/Users/'));
assert.equal(spawnSync(process.execPath,['--check'],{input:review.split('<script>')[1].split('</script>')[0]}).status,0);
assert.equal(records.filter(r=>r.f).length,105);
assert.equal(records.filter(r=>r.portal).length,1);
assert.equal(records.filter(r=>r.login).length,1);
assert.equal(records.filter(r=>r.fp+r.fm>0).length,73);
assert.equal(records.reduce((n,r)=>n+r.fp,0),3249);
assert.equal(records.reduce((n,r)=>n+r.fm,0),583);
const africa = json('data/africa-review-summary.json');
const africaPage = read('research/africa-134/index.html');
const selection = JSON.parse(africaPage.split('id="data">')[1].split('</script>')[0]);
assert.equal(africa.reviewDate, '2026-12-14');
assert.equal(africa.reviewDate,release.follow_up.africa_review.date);
assert.equal(africa.countries.length,52);
assert.equal(africa.countries.reduce((s,c)=>s+c.union,0),202);
assert.equal(africa.counts.manual_and_profile_overlap,33);
assert.equal(africa.counts.universities_in_analysis_denominator,1331);
assert.equal(africa.coveragePercent,15.18);
assert.equal(africa.countries.reduce((s,c)=>s+c.followUp.institutions,0),134);
assert.equal(new Set(selection.map(r=>r.k)).size,134);
assert.equal(new Set(selection.map(r=>r.c)).size,34);
assert.equal(selection.filter(r=>records.some(a=>a.f && a.k===r.k)).length,17);
assert.equal(selection.reduce((s,r)=>s+r.p,0),280);
assert.equal(selection.reduce((s,r)=>s+r.m,0),236);
assert.equal(release.follow_up.source_review.verified,293);
assert.equal(release.follow_up.source_review.partial,72);
assert.equal(release.follow_up.source_review.blocked,0);
for (const [s,n] of Object.entries({read:21,partial:67,missing:46})) {
  assert.equal(africa.followUp[s],n);
  assert.equal(selection.filter(r=>r.s===s).length,n);
}
for (const content of [review,africaPage]){
  assert(!/@@|\/Users\/|research_work\/|local_evidence|\"queries\"|\/var\/folders\/|\"read_urls\"|turn\d+(?:view|search)\d+/.test(content));
  assert.equal(spawnSync(process.execPath,['--check'],{input:content.split('<script>')[1].split('</script>')[0]}).status,0);
}
for(const row of [...selection,...records]){
  if (row.s!=='missing') assert(row.u.length>0);
  for (const u of row.u){
    const url = new URL(u);
    assert(['https:','http:'].includes(url.protocol) && !url.username && !url.password);
    assert(![...url.searchParams.keys()].some(k=>/^(auth|token|state|key|access_token|signature|session|password|api_key|user|nonce|redirect)$/i.test(k)));
  }
}
for(const html of [outer,read('research/index.html'),read('securew2/index.html')]) {
  assert(html.includes('recheck-365/') && html.includes('africa-134/'));
  assert(html.includes('3,733') && html.includes('28.46%') && html.includes('3,100') && html.includes('oceania/'));
  assert(!html.includes('3,594') && !html.includes('27.50%'));
}
assert(!inner.includes('integrated 6 Dec 2026'));
for (const [mode, current] of Object.entries(rows)) {
  assert.equal(current.length, 159);
  assert.equal(new Set(current.map(r => r.iso3)).size, 159);
  for (const row of current) {
    const source = countryByName.get(row.country);
    assert(source, row.country);
    assert.equal(row.total, source.universities);
    assert.equal(row.guideFound + row.guideNotFound, row.total);
    assert.equal(row.explicitBlank + row.explicitValue + row.realIdentity + row.notSpecified, row.profileTotal);
    assert(row.guideFound <= source.classified_manual_universities);
    assert.equal(row.allNetworkCovered, source.inclusive_union);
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
for (const [name, text] of [['guide', inner], ['profile', profile], ['results', read('research/index.html')], ['oceania',read('research/oceania/index.html')]]) {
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
console.log(JSON.stringify({ valid: true, countries: 159, canonical_institutions: 13115, eligible_union: 3733, classified_guide_observations: 2800, easyroam_included: 68, easyroam_hold: 0, retained_profile_snapshots: 'unchanged', script_syntax: 'passed' }, null, 2));
