"""Recompute public totals from the reconciled 12 December institution and guide records."""
import csv
from collections import Counter, defaultdict
from urllib.parse import urlsplit
import json
import re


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
    summary['review_dates']['follow_up_reviews'] = '11–12 December 2026, including the China review and the 365-institution source check'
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
    summary['follow_up'] = dict(
        institutions=len(prior), eligible_union=sum(int(u['covered_including_holds']) for u in prior),
        portal_mentioned=sum(int(u['portal_record']) for u in prior),
        document_login_required=len(gates | new_gates), source_review={
            k:audit[k] for k in ('schools','countries','verified','partial','blocked','visual_pdf_pages',
            'separate_images','rendered_pdf_documents','schools_with_visual_material','new_official_manual',
            'new_official_app_profile','new_captive_portal','new_login_required')})
    return us, obs, sample


def publish_review(work, repo, sample):
    """Only public bibliographic fields and editorial notes go into this page."""
    source=work/'full_review_365_2026-12-12'
    dest=repo/'research/recheck-365'
    dest.mkdir(parents=True,exist_ok=True)
    data=[]
    for r in sample:
        links=[r['source_url']]
        if r['global_key']=='AEU:Asia:VN-0057':
            links.append('https://dut.udn.vn/TrangSinhVien/Tintuc/id/11865')
        for url in links:
            parts=urlsplit(url)
            assert parts.scheme in ('http','https') and parts.hostname and not (parts.username or parts.password)
            assert not re.search(r'(?i)[?&](?:session|auth|sig|access_token|signature|state|token|user|code|key|password|nonce|redirect)=',url)
        row=dict(k=r['global_key'],i=r['institution'],c=r['country'],cc=r['country_code'],s=r['review_status'],
                 t=r['summary_ko'].split(' · '),p=int(r['visual_pdf_pages']),m=int(r['separate_images']),
                 a=int(r['additional_text_only_pdf_pages']),n=r['note'],u=links)
        assert not re.search(r'/Users/|research_work/|[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}|[0-9]{9}',row['n'])
        data.append(row)
    page=(source/'template.html').read_text()
    nav='<nav><a href="../../">Guide map</a><a href="../../securew2/">Profile maps</a><a href="../">Global results</a><a href="../../data/global-research-summary.json">Summary JSON</a></nav>'
    page=re.sub(r'<nav>.*?</nav>',lambda _:nav,page,count=1,flags=re.S)
    page=page.replace('출처와 확인 시도 주소','대표 출처 또는 열람 시도 주소')
    page=page.replace('@@COUNTRIES@@',str(len({r['c'] for r in data})))
    page=page.replace('@@DATA@@',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c'))
    assert '@@' not in page and '.csv"' not in page and '.md"' not in page
    (dest/'index.html').write_text(page)
