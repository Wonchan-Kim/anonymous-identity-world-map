"""Join the December guide audit and Oceania supplement without modifying archived inputs."""
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from reconcile_release import counts, csv_rows, public_link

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
TABLES = {'rates':'rates', 'coverage':'coverage', 'sensitivity':'sensitivity',
          'android':'android-and-other-decisions', 'pooled':'extended-comparison'}
FIELDS = ('country','institution','network','status','identity','url','raw','reviewed',
          'reference','provisional','raw_cell','reviewed_cell')

def number(value):
    if value == 'NA':
        return None
    if re.fullmatch(r'[0-9]+',value):
        return int(value)
    if re.fullmatch(r'[0-9]+\.[0-9]+', value):
        return float(value)
    return value

def save_csv(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        for r in rows:
            assert not any(isinstance(v,str) and v.startswith(('=', '+', '-', '@')) for v in r.values())
            w.writerow({k:'NA' if v is None else v for k,v in r.items()})

def publish(workspace, destination, date):
    path = workspace / 'output/overleaf/Oceania'
    rows = csv_rows(path/'network-decisions.csv')
    assert len(rows) == len({(r['id'],r['network']) for r in rows}) == 96
    output = {'date':date, 'decisions':[]}
    for r in rows:
        assert r['country'] in COUNTRIES
        assert r['network'] in ('eduroam','school_wifi')
        assert int(r['reference']) == (r['status'] in ('manual','general','installer'))
        for stage in ('raw','reviewed'):
            assert r[stage+'_cell'] == (('TN','FN'),('FP','TP'))[int(r[stage])][int(r['reference'])]
        item = {k:number(r[k]) for k in FIELDS}
        # Prefer a public landing page over a keyed PDF URL or restricted link.
        links = [r['url'],r['extra']]
        if r['status']=='restricted':
            links.reverse()
        item['url'] = next((u for u in links if public_link(u) and u.startswith('https://')
                            and 'service-now.com' not in u and 'auth_redirect' not in u), '')
        assert item['url'] or not item['reference'], r['id']
        output['decisions'].append(item)
    for key, filename in TABLES.items():
        output[key] = [{k:number(v) for k,v in row.items()} for row in csv_rows(path/(filename+'.csv'))]
    for key in ('decisions', *TABLES):
        save_csv(destination/('oceania-'+key+'.csv'), output[key])
    (destination/'oceania-review.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
    return rows,output

def integrate(root, repo, date, summary, countries, universities, observations, cats):
    rows, export = publish(root, repo/'data', date)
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
    summary['review_dates']['Oceania']='16 December 2026, matched to June decisions for 40 Australian and eight New Zealand universities'
    summary['limitations'][0]='The sample includes 159 countries and territories. The roster preserves historical institutions.'
    summary['limitations'][4]=f"Coverage includes {summary['global_university_counts']['eligible_identity_unclassified_only']} institutions whose only eligible Android route awaits identity classification."
    summary['limitations'].append('Discovery counts public instructions across platforms. Android coverage also includes documented provisioning routes. The two totals overlap.')
    summary['oceania']=dict(review_date=date,network_decisions=len(rows), classified_pairs=sum(r['identity'] in CATEGORIES for r in rows),
        classified_procedures=len(procedures), guide_entry='research/oceania/', evidence='data/oceania-review.json',
        shared_procedure='One Adelaide procedure covers both networks and both predecessor rosters.',
        provisioning='Only institution-adopted Android workflows with supporting evidence count. Unspecified installers are excluded from Android totals.',
        review_rates=[m for m in export['rates'] if m['group']=='Oceania'], pooled_rates=export['pooled'])
    # Broad guide discovery is a separate measure from the Android union.
    supplement=root/'tmp/fpr_review/replication/Appendix_C'
    prior={r['country_code']:r for r in csv_rows(supplement/'countries.csv')}
    results=[]
    for country in countries:
        code=country['country_code']
        if code in COUNTRIES:
            src=next(r for r in export['coverage'] if r['sample']==code)
            n,yes=src['roster_entries'],src['with_guide']
        else:
            src=prior[code]
            n,yes=int(src['universities']),int(src['guides'])
        e,w,b=map(int,(src['eduroam'],src['campus'],src['both' if code in COUNTRIES else 'both_networks']))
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
