"""Join the December guide audit and Oceania supplement without modifying archived inputs."""
import csv
import json
from collections import Counter, defaultdict
from reconcile_release import counts, csv_rows

COUNTRIES = {'AU': 'Australia', 'NZ': 'New Zealand'}
CATEGORIES = {'explicit_blank': 'explicit_blank', 'separate_value': 'explicit_value',
              'same_identity': 'same_as_identity', 'no_instruction': 'not_mentioned'}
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

def integrate(root, repo, date, summary, countries, universities, observations, cats):
    # Only the country aggregates enter the map. Keep institution records local.
    fields = ('id', 'country', 'institution', 'network', 'identity', 'status', 'url')
    rows = [{k:r[k] for k in fields} for r in csv_rows(root/'output/overleaf/Oceania/network-decisions.csv')]
    assert len(rows) == len({(r['id'], r['network']) for r in rows}) == 96
    assert all(r['country'] in COUNTRIES and r['network'] in ('eduroam', 'school_wifi') for r in rows)
    assert len(countries)==157 and len(universities)==13067 and len(observations)==2763
    assert not any(r['country_code'] in COUNTRIES for r in countries)
    schools = defaultdict(list)
    procedures = {}
    for r in rows:
        key = 'Oceania:'+r['id']
        schools[key].append(r)
        if r['identity'] not in CATEGORIES:
            continue
        shared = r['id'] in ('AU22','AU33')
        oid = 'Oceania:Adelaide:joint' if shared else key+':'+r['network']
        rec = procedures.setdefault(oid, dict(observation_id=oid, country=COUNTRIES[r['country']],
            category=CATEGORIES[r['identity']], network_views=[], covered_global_keys=[]))
        assert rec['category']==CATEGORIES[r['identity']]
        for attr, value in [('covered_global_keys',key),('network_views',r['network'])]:
            if value not in rec[attr]:
                rec[attr].append(value)
    assert len(procedures)==37 and len(schools)==48
    joint=[r for r in rows if r['id'] in ('AU22','AU33')]
    assert len(joint)==4 and len({r['url'] for r in joint})==1
    additions=[]
    for key, pair in schools.items():
        x,y=pair
        assert x['institution']==y['institution'] and x['network']!=y['network']
        labels={CATEGORIES[r['identity']] for r in pair if r['identity'] in CATEGORIES}
        additions.append(dict(global_key=key, country_code=x['country'], country=COUNTRIES[x['country']],
            regional_cohorts=['Oceania'],identity_categories=sorted(labels), classified_manual=bool(labels),
            eligible_identity_unclassified=any(r['identity']=='unresolved' for r in pair),
            Android_onboarding=x['id'] in ONBOARDING))
    universities.extend(additions)
    observations.extend(procedures.values())
    assert len({u['global_key'] for u in universities})==len(universities)
    for code,name in COUNTRIES.items():
        subset=[u for u in additions if u['country_code']==code]
        labels=Counter(p['category'] for p in procedures.values() if p['country']==name)
        countries.append(dict(country=name,country_code=code,regional_cohorts=['Oceania'],**counts(subset),
            classified_guide_observation_records=sum(labels.values()),
            guide_observation_categories={k:labels[k] for k in cats},
            university_categories_nonexclusive={k:sum(k in u['identity_categories'] for u in subset) for k in cats}))
    countries.sort(key=lambda x:x['country'].casefold())
    summary['regions'].append(dict(region='Oceania',**counts(additions)))
    summary.update(compiled_on=date, countries_or_territories=len(countries),global_university_counts=counts(universities))
    freq=Counter(o['category'] for o in observations)
    summary['classified_guide_observations']=dict(records=len(observations),
        categories=[dict(category=k,guide_observation_records=freq[k],observation_percent=round(100*freq[k]/len(observations),2),
            universities_nonexclusive=sum(k in u['identity_categories'] for u in universities)) for k in cats],
        universities_with_multiple_categories=sum(len(u['identity_categories'])>1 for u in universities))
    summary['review_dates']['Oceania']='16 December 2026'
    summary['limitations'][0]='The sample includes 159 countries and territories. The roster preserves historical institutions.'
    summary['limitations'][4]=f"Coverage includes {summary['global_university_counts']['eligible_identity_unclassified_only']} institutions whose only eligible Android route awaits identity classification."
    summary['limitations'].append('Discovery counts public instructions across platforms. Android coverage also includes documented provisioning routes. The two totals overlap.')
    # Broad guide discovery is a separate measure from the Android union.
    supplement=root/'tmp/fpr_review/replication/Appendix_C'
    prior={r['country_code']:r for r in csv_rows(supplement/'countries.csv')}
    results=[]
    for country in countries:
        code=country['country_code']
        if code in COUNTRIES:
            cohort = [r for r in rows if r['country']==code]
            found = [r for r in cohort if r['status'] in ('manual', 'general', 'installer')]
            eduroam = {r['id'] for r in found if r['network']=='eduroam'}
            campus = {r['id'] for r in found if r['network']=='school_wifi'}
            n, yes = len({r['id'] for r in cohort}), len(eduroam | campus)
            e, w, b = len(eduroam), len(campus), len(eduroam & campus)
        else:
            src=prior[code]
            n,yes=int(src['universities']),int(src['guides'])
            e,w,b=map(int,(src['eduroam'],src['campus'],src['both_networks']))
        assert n==country['universities'] and e+w-b==yes and yes<=n
        detail=dict(institutions=n,with_guide=yes,eduroam=e,campus=w,both_networks=b)
        country['public_guides']=detail
        results.append(dict(country_code=code,country=country['country'],**detail))
    save_csv(repo/'data/public-guide-coverage.csv',results)
    total={k:sum(r[k] for r in results) for k in detail}
    assert list(total.values())==[13115,3100,2022,1477,399]
    summary['public_guides']=dict(**total,coverage_percent=round(100*total['with_guide']/total['institutions'],2),
        scope='Manual, general and installer guidance across platforms. Each institution counts once across networks.')
    return summary['global_university_counts']
