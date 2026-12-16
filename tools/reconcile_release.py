"""Recompute public totals from the reconciled 12 December institution and guide records."""
import csv
from collections import Counter, defaultdict
import json


def counts(rows):
    manual = sum(r['classified_manual'] for r in rows)
    app = sum(r['Android_onboarding'] for r in rows)
    both = sum(r['classified_manual'] and r['Android_onboarding'] for r in rows)
    broader = [r for r in rows if r['classified_manual'] or r['eligible_identity_unclassified']]
    overlap = sum(r['Android_onboarding'] for r in broader)
    strict = manual + app - both
    union = len(broader) + app - overlap
    return dict(universities=len(rows), classified_manual_universities=manual,
                Android_onboarding_universities=app, eligible_manual_including_holds_universities=len(broader),
                eligible_manual_and_onboarding=overlap, eligible_manual_without_onboarding=len(broader)-overlap,
                onboarding_without_any_eligible_manual=app-overlap, manual_and_onboarding=both,
                manual_only=manual-both, onboarding_only=app-both, classified_manual_or_onboarding_union=strict,
                eligible_identity_unclassified_only=union-strict, inclusive_union=union,
                without_verified_eligible_route=len(rows)-union, coverage_percent=round(100*union/len(rows), 2))


def csv_rows(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def reconcile(work, summary, countries, cats, date):
    latest = work / 'originals_review_1609_2026-12-12'
    review = work / 'full_review_365_2026-12-12'
    us = json.loads((latest / 'universities.json').read_text())['universities']
    obs = json.loads((latest / 'manual_observations.json').read_text())['observations']
    check = json.loads((latest / 'summary.json').read_text())
    by_key = {u['global_key']: u for u in us}
    assert len(us) == len(by_key) == 13067
    assert len(obs) == len({o['observation_id'] for o in obs}) == 2763
    categories = defaultdict(set)
    by_country = defaultdict(list)
    for o in obs:
        assert o['category'] in cats and o['covered_global_keys']
        by_country[o['country']].append(o['category'])
        for key in o['covered_global_keys']:
            assert by_key[key]['country'] == o['country']
            categories[key].add(o['category'])
    for k,u in by_key.items():
        assert set(u['identity_categories']) == categories[k]
        assert bool(categories[k]) == u['classified_manual']
    for c in countries:
        subset = [u for u in us if u['country_code'] == c['country_code']]
        assert len(subset) == c['universities'] and all(u['country']==c['country'] for u in subset)
        values = Counter(by_country[c['country']])
        c.update(counts(subset), classified_guide_observation_records=sum(values.values()),
                 guide_observation_categories={k: values[k] for k in cats},
                 university_categories_nonexclusive={k: sum(k in u['identity_categories'] for u in subset) for k in cats})
    total = counts(us)
    saved = check['global_current']
    for key,other in [('inclusive_union','inclusive'),('classified_manual_universities','classified_manual'),
                      ('Android_onboarding_universities','app'),('eligible_manual_including_holds_universities','manual_including_holds'),
                      ('classified_manual_or_onboarding_union','strict'),('without_verified_eligible_route','uncovered')]:
        assert total[key] == saved[other] == sum(c[key] for c in countries), key
    assert len(countries)==157 and sum(c['classified_guide_observation_records'] for c in countries)==len(obs)
    summary.update(compiled_on=date, global_university_counts=total)
    regions = summary['regions']
    for region in regions:
        region.update(counts([u for u in us if region['region'] in u['regional_cohorts']]))
    summary['Asia_Europe_unique'] = counts([u for u in us if {'Asia','Europe'}.intersection(u['regional_cohorts'])])
    duplicates = summary['cross_region_deduplication']
    for metric,key in [('universities','universities_removed'),('inclusive_union','inclusive_covered_overlap_removed'),
                       ('classified_manual_universities','classified_manual_overlap_removed'),
                       ('Android_onboarding_universities','Android_onboarding_overlap_removed')]:
        duplicates[key]=sum(r[metric] for r in regions)-total[metric]
    assert duplicates['universities_removed']==583
    frequency = Counter(o['category'] for o in obs)
    assert frequency == check['global_categories']
    summary['classified_guide_observations'] = dict(
        records=len(obs), categories=[dict(category=cat, guide_observation_records=frequency[cat],
        observation_percent=round(100*frequency[cat]/len(obs),2),
        universities_nonexclusive=sum(cat in v for v in categories.values())) for cat in cats],
        universities_with_multiple_categories=sum(len(v)>1 for v in categories.values()))
    summary['review_dates']['follow_up_reviews'] = '11–14 December 2026'
    summary['review_dates']['Africa'] = '2 November 2026 baseline, later reconciliations and a targeted 14 December 2026 review'
    summary['limitations'] = [
        'The sampling frame spans 157 country and territory cohorts. Oceania appears only in separate configuration snapshots.',
        'Regional rows overlap. Global results count each matched institution and each shared observation once.',
        'The seven-country South America group excludes Costa Rica and Trinidad and Tobago, which have their own group.',
        'Historical institutions and recorded aliases retain their original sampling units.',
        'Inclusive coverage counts 35 institutions with only an eligible manual procedure awaiting identity classification.',
        'Procedure families, network routes and institution records use different counting units. Guides can appear in both network views.',
        'Unverified, inaccessible and non-EAP material stays outside the identity categories. An eligible guide without an instruction counts as not mentioned.',
        'Android may be established by device context. The study excluded captive portals, shared keys and unrelated apps.',
        'Profile samples may overlap. The research describes public guidance and configuration fields. Actual identity transmission was not measured.',
        'Source dates and review depth vary. A missing public procedure does not establish that campus Wi-Fi is absent.',
    ]
    prior = csv_rows(latest / 'combined_2299.csv')
    sample = csv_rows(review / 'review_365.csv')
    keys = {u['global_key'] for u in sample}
    assert len(prior)==len({u['global_key'] for u in prior})==2299
    assert len(sample)==len(keys)==365 and keys <= {u['global_key'] for u in prior}
    assert keys == {u['global_key'] for u in csv_rows(latest / 'review_1609.csv') if u['review_depth']=='screened'}
    assert all(by_key[k]['coverage_category']=='no_verified_eligible_Android_route' for k in keys)
    gates = {u['global_key'] for u in prior if int(u['login_required_record'])}
    new_gates = {u['global_key'] for u in sample if int(u['credentials_required'])}
    assert new_gates - gates == {'AEU:Asia:VN-0057'}
    audit = json.loads((review/'summary.json').read_text())
    for flag in ('verified','partial','blocked'):
        assert audit[flag]==sum(x['review_status']==flag for x in sample)
    for field,csv_field in [('visual_pdf_pages','visual_pdf_pages'),('separate_images','separate_images')]:
        assert audit[field]==sum(int(x[csv_field]) for x in sample)
    recent = work / 'recheck_105_2026-12-12'
    final = csv_rows(recent / 'updated_365.csv')
    follow = csv_rows(recent / 'updated_2299.csv')
    assert len(final) == 365 and {u['global_key'] for u in final} == keys
    assert len(follow) == 2299 and {u['global_key'] for u in follow} == {u['global_key'] for u in prior}
    subset = [r for r in final if r['review105_id']]
    subset_keys = {r['global_key'] for r in subset}
    assert subset_keys == {r['global_key'] for r in sample if r['review_status'] != 'verified'}
    assert len(subset_keys)==105 and len({r['country_code'] for r in subset})==47
    assert all(r['final_status'] == (r['review105_status'] or r['review_status']) for r in final)
    portal_keys = {r['global_key'] for r in follow if int(r['final_captive_portal'])}
    assert portal_keys - {r['global_key'] for r in prior if int(r['portal_record'])} == {'AEU:Asia:TH-0007'}
    login_keys = {r['global_key'] for r in follow if int(r['final_credentials_required'])}
    assert login_keys == gates | new_gates
    assert (len(portal_keys), len(login_keys)) == (100,39)
    assert not any(int(r['covered_including_holds']) for r in follow if r['global_key'] in keys)
    extra = json.loads((recent / 'summary.json').read_text())
    assert not (extra['additional_manual_android_eap'] or extra['additional_android_onboarding'])
    assert sum(int(r['review105_pdf_pages']) for r in subset) == extra['pdf_pages'] == 3249
    assert sum(int(r['review105_images']) for r in subset) == extra['images'] == 583
    final_counts = {s: sum(u['final_status']==s for u in final) for s in ('verified','partial','blocked')}
    assert list(final_counts.values()) == [293,72,0]
    africa_path = work / 'africa_134_2026-12-14'
    afr = [json.loads(s) for s in (africa_path/'audit.jsonl').read_text().splitlines() if s]
    afr_keys = {r['global_key'] for r in afr}
    assert len(afr_keys)==len(afr)==134 and len({u['country_code'] for u in afr})==34
    assert afr_keys <= {r['global_key'] for r in follow}
    assert len(afr_keys & keys) == 17 and (afr_keys & keys) == (afr_keys & subset_keys)
    assert all('Africa' in by_key[k]['regional_cohorts'] and
               by_key[k]['coverage_category']=='no_verified_eligible_Android_route' for k in afr_keys)
    assert not any(any(r['eligible_new'].values()) for r in afr)
    africa_counts = Counter(r['status'] for r in afr)
    assert africa_counts == {'read':21,'partial':67,'missing':46}
    visual_schools = sum(any(int(u[k] or 0) for k in ('visual_pdf_pages','separate_images',
                         'review105_pdf_pages','review105_images')) for u in final)
    assert visual_schools==292
    summary['follow_up'] = dict(
        institutions=len(follow), eligible_union=sum(int(u['covered_including_holds']) for u in follow),
        portal_mentioned=len(portal_keys), document_login_required=len(login_keys))
    assert summary['follow_up']['eligible_union']==41
    return us, obs
