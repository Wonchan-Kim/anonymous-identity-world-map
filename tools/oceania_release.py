"""Join the Android ledgers to the current institution-level public guide review."""
import csv
import json
import re
from collections import Counter, defaultdict
from reconcile_release import counts, csv_rows

COUNTRIES = {'AU': 'Australia', 'NZ': 'New Zealand'}
# Only include a named Android-capable provisioning workflow with institutional
# instructions. A general pointer to an unspecified installer does not suffice.
ONBOARDING = {
    'AU05': 'geteduroam', 'AU08': 'SecureW2', 'AU09': 'SecureW2', 'AU10': 'geteduroam',
    'AU12': 'SecureW2', 'AU14': 'SecureW2', 'AU22': 'Adelaide University Onboard',
    'AU26': 'geteduroam', 'AU32': 'UNSW Android installer', 'AU33': 'Adelaide University Onboard',
    'NZ05': 'geteduroam', 'NZ06': 'geteduroam',
}

def save_csv(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        for r in rows:
            assert not any(isinstance(v,str) and v.startswith(('=', '+', '-', '@')) for v in r.values())
            w.writerow({k:'NA' if v is None else v for k,v in r.items()})

# Explicit schema: inputs with source URLs, private review notes or workflow
# comparisons must never be copied into the public release.
EXPORTS = {
    'Coverage': ('coverage-by-region', 'region sample eduroam campus both_networks any_guide no_guide guide_pct method_only union classified_manual confirmed_pending general installer no_name_institutions'),
    'Unconfirmed': ('guide-dispositions', 'region category institutions no_guide share_pct sample full_pct'),
    'Instructions': ('manual-instructions', 'label procedures total pct equal_weight_pct change_pp'),
    'Comparison': ('network-comparison', 'sample label eduroam eduroam_n campus campus_n ed_pct ca_pct gap both ed_only ca_only neither'),
    'Values': ('outer-identity-formats', 'group n anonymous realm_only fixed_alias examples pct other_or_absent without_alias_pct'),
}


def export_aggregates(review, repo):
    tables = {}
    for name, (public, columns) in EXPORTS.items():
        fields = columns.split()
        rows = csv_rows(review / (name + '.csv'))
        assert list(rows[0]) == fields
        for row in rows:
            for k, v in row.items():
                if k in ('label', 'region', 'category', 'group') or (name == 'Comparison' and k == 'sample'):
                    assert re.fullmatch(r'[A-Za-z0-9_ ]{1,32}', v), (k, v)
                else:
                    assert re.fullmatch(r'-?[0-9]+(?:[.][0-9]+)?', v) or v == '', (k, v)
        with (repo / 'data' / (public + '.csv')).open('w', encoding='utf-8-sig', newline='') as dest:
            writer = csv.DictWriter(dest, fieldnames=fields, lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
        tables[name] = rows
    return tables


def integrate(root, repo, date, summary, countries, universities, observations, cats):
    review = root / 'output/overleaf/Review/Study-review'
    tables = export_aggregates(review, repo)
    expected = json.loads((review/'Summary.json').read_text())
    coverage = {r['region']: r for r in tables['Coverage']}
    # Only reuse the independently verified onboarding decisions. Manual
    # classifications and network eligibility now come from the final review.
    onboarding = {u['global_key']: u['Android_onboarding'] for u in universities}
    assert len(onboarding) == 13067
    for r in csv_rows(root / 'output/overleaf/Oceania/network-decisions.csv'):
        assert r['country'] in COUNTRIES
        onboarding[r['id']] = r['id'] in ONBOARDING
    roster = csv_rows(review/'Roster.csv')
    by_key = {r['global_key']: r for r in roster}
    assert set(by_key) == set(onboarding) and len(by_key) == len(roster) == 13115
    names = {c['country_code']: c['country'] for c in countries}
    names.update(COUNTRIES)
    by_code = defaultdict(list)
    by_region = defaultdict(list)
    for r in roster:
        code = r['country_code']
        r.update(country=names[code], classified_manual=r['primary_evidence']=='classified_manual',
                 eligible_identity_unclassified=r['primary_evidence']=='confirmed_pending',
                 Android_onboarding=onboarding[r['global_key']], identity_categories=set())
        assert (int(r['eduroam']) | int(r['campus'])) == int(r['any_guide'])
        assert (int(r['eduroam']) & int(r['campus'])) == int(r['both_networks'])
        by_code[code].append(r)
        by_region[r['continent']].append(r)
    universities[:] = roster

    # A shared procedure is counted once overall, once per applicable network,
    # and once for each institution it serves in the institution percentages.
    records = {}
    links = set()
    for row in csv_rows(review/'Links.csv'):
        pid, key, net = row['procedure_id'], row['global_key'], row['network']
        assert (pid, key, net) not in links
        links.add((pid, key, net))
        r = by_key[key]
        assert net in ('eduroam', 'campus') and r[net] == '1'
        cat = row['category']
        assert cat in cats and row['example_format'] in ('anonymous','realm_only','fixed_alias','none')
        r['identity_categories'].add(cat)
        details = dict(country=r['country'], category=cat, example=row['example_format']!='none',
                       personal=row['format']=='personal')
        rec = records.setdefault(pid, dict(**details, members=defaultdict(set)))
        assert all(rec[k]==v for k,v in details.items())
        rec['members']['school_wifi' if net=='campus' else net].add(key)
    assert all(bool(r['identity_categories']) == r['classified_manual'] for r in roster)
    observations[:] = records.values()
    assert len(observations) == expected['procedure_count']
    assert sum(len(r['members'])==2 for r in observations)==expected['shared_across_networks']
    assert len({(p,k) for p,k,n in links})==expected['links']
    groups = defaultdict(list)
    for rec in observations:
        groups[rec['country']].append(rec)

    def describe(group, rows):
        c = coverage[group]
        result = counts(rows)
        public = dict(institutions=len(rows), with_guide=sum(int(r['any_guide']) for r in rows),
                      **{k:sum(int(r[k]) for r in rows) for k in ('eduroam','campus','both_networks')})
        assert public == dict(institutions=int(c['sample']),with_guide=int(c['any_guide']),
                              **{k:int(c[k]) for k in ('eduroam','campus','both_networks')})
        assert result['classified_manual_universities'] == int(c['classified_manual'])
        result.update(public_guides=public, method_only=int(c['method_only']),
                      guide_or_method=int(c['union']), example_institutions=int(c['no_name_institutions']))
        return result

    countries.clear()
    for code, name in sorted(names.items(),key=lambda item:item[1].casefold()):
        rows = by_code[code]
        cohort = {r['continent'] for r in rows}
        assert len(cohort)==1
        freq = Counter(rec['category'] for rec in groups[name])
        countries.append(dict(country=name, country_code=code, regional_cohorts=sorted(cohort),
            **describe(code,rows), classified_guide_observation_records=sum(freq.values()),
            example_procedures=sum(rec['example'] for rec in groups[name]),
            guide_observation_categories={k:freq[k] for k in cats},
            university_categories_nonexclusive={k:sum(k in r['identity_categories'] for r in rows) for k in cats}))
    save_csv(repo/'data/public-guide-coverage.csv',
             [dict(country_code=c['country_code'],country=c['country'],**c['public_guides']) for c in countries])
    summary['regions'] = [dict(region=reg, **describe(reg,rows)) for reg, rows in sorted(by_region.items())]
    summary['Asia_Europe_unique'] = counts(by_region['Asia']+by_region['Europe'])
    summary.pop('cross_region_deduplication',None)
    summary['regional_basis'] = 'Each institution belongs to one continent in the study roster.'
    totals = counts(roster)
    assert len(countries)==159 and sum(c['inclusive_union'] for c in countries)==totals['inclusive_union']
    summary.update(compiled_on=date, countries_or_territories=len(countries), global_university_counts=totals)
    global_row = describe('All',roster)
    summary['public_guides'] = dict(**global_row['public_guides'], coverage_percent=float(expected['guide_pct']),
        without_guide=expected['no_guide'], method_only=expected['method_only'], guide_or_method=expected['union'],
        primary_evidence=dict(classified_manual=expected['classified_manual'],manual_unclassified=expected['confirmed_pending'],
                              general=expected['general'],installer=expected['installer']),
        unsuccessful_searches=sum(r['table4_code']=='no_source' for r in roster),
        scope='Public member instructions across platforms. Institutions count once across networks.')
    freq = Counter(rec['category'] for rec in observations)
    breakdown = {r['label']:r for r in tables['Instructions']}
    assert all(freq[k]==int(breakdown[k]['procedures']) for k in cats)
    summary['classified_guide_observations'] = dict(records=len(records),
        categories=[dict(category=k, guide_observation_records=freq[k],
                         observation_percent=float(breakdown[k]['pct']),
                         universities_nonexclusive=sum(k in r['identity_categories'] for r in roster)) for k in cats],
        universities_with_multiple_categories=sum(len(r['identity_categories'])>1 for r in roster),
        shared_across_networks=expected['shared_across_networks'])
    summary['no_account_name'] = dict(procedures=sum(rec['example'] for rec in observations),
        procedure_percent=float(breakdown['no_account_name']['pct']), institutions=expected['no_name_institutions'],
        institution_percent=round(100*expected['no_name_institutions']/totals['classified_manual_universities'],2),
        matched_institutions=expected['matched'],
        definition='A complete example omitting the account name, including an optional or fallback value.')
    for row in summary['profile_field_snapshots']:
        v = next(t for t in tables['Values'] if t['group'].lower()==row['dataset'])
        assert row['profiles']==int(v['n'])
        row.update(exists=int(v['examples']), missing=int(v['other_or_absent']),
                   missing_pct=round(100*int(v['other_or_absent'])/int(v['n']),2),
                   no_account_name_pct=float(v['pct']),
                   value_formats={k:int(v[k]) for k in ('anonymous','realm_only','fixed_alias')},
                   interpretation='Stored profile values describe the configuration. Actual device behaviour can vary.')
    summary['review_dates'].update(Oceania='16 December 2026',public_guide_review=date)
    summary['scope']='University Wi-Fi guidance and separate Android profile collections'
    summary['limitations']=[
        'The study covers a nonrandom sample of institutions. Source availability and review dates vary.',
        'An absent public guide does not establish that Wi-Fi service is unavailable.',
        'Public guidance and Android onboarding overlap. The two coverage measures must not be added.',
        'The manual analysis excludes visitor-only procedures, web sign-in and unresolved evidence.',
        'A procedure may cover both networks or multiple institutions. The global total counts it once.',
        'The primary instruction and the presence of a complete example omitting an account name are distinct measures.',
        'Profile collections may overlap. Published instructions and stored settings do not measure transmission rates.'
    ]
    return totals
