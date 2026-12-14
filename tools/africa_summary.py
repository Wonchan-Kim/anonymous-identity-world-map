"""Build the public Africa aggregate from the same country ledger as the maps."""

import json
from collections import Counter, defaultdict


def write_africa_summary(work, repo, countries, summary, african_rows, date):
    """Write aggregate counts only, keeping the selected review separate from coverage."""
    released = json.loads((work / 'africa_134_2026-12-14' / 'summary.json').read_text(encoding='utf-8'))
    region, = [r for r in summary['regions'] if r['region'] == 'Africa']
    cohort = sorted((r for r in countries if 'Africa' in r['regional_cohorts']), key=lambda r: r['country'])
    names = {c['country_code']: c['country'] for c in cohort}
    assert len(names) == len(cohort) == released['africa']['countries']
    categories = ['explicit_blank', 'explicit_value', 'same_as_identity', 'not_mentioned']
    states = ('read', 'partial', 'missing')
    by_country = defaultdict(Counter)
    overall = Counter()
    assert len(african_rows) == len({r['global_key'] for r in african_rows}) == released['selection_size']
    for row in african_rows:
        code, state = row['country_code'], row['status']
        assert names[code] == row['country'] and state in states
        assert row['review_date'] == released['date']
        assert not any(row['eligible_new'].values()) and row['identity_category_new'] is None
        by_country[code][state] += 1
        overall[state] += 1
    assert dict(overall) == released['status'] and len(by_country) == released['reviewed_countries']

    def status_counts(counter):
        return {'institutions': sum(counter.values()), **{key: counter[key] for key in states}}

    review = {
        'reviewDate': released['date'],
        'countries': len(by_country),
        **status_counts(overall),
        'pdfPageChecks': sum(r['visual_pages'] for r in african_rows),
        'imageChecks': sum(r['images'] for r in african_rows),
        'newManual': 0, 'newOnboarding': 0, 'newCaptivePortal': 0, 'newGuideLoginRequired': 0,
        'scope': 'The follow-up covers selected institutions within the regional cohort. '
                 'Read refers to the selected material, partial to incomplete checks, '
                 'and missing to cases without a relevant source text.',
    }
    assert review['pdfPageChecks'] == released['pdf_page_checks']
    assert review['imageChecks'] == released['image_checks']
    rows = []
    for c in cohort:
        code = c['country_code']
        total = c['universities']
        manual = c['eligible_manual_including_holds_universities']
        profile = c['Android_onboarding_universities']
        both = c['eligible_manual_and_onboarding']
        union = c['inclusive_union']
        observations = {key: c['guide_observation_categories'][key] for key in categories}
        assert sum(observations.values()) == c['classified_guide_observation_records'] == manual
        assert manual + profile - both == union == total - c['without_verified_eligible_route']
        subset = status_counts(by_country.get(code, Counter()))
        assert subset['institutions'] <= total - union
        rows.append({
            'country': names[code], 'code': code, 'denominator': total, 'manual': manual,
            **observations, 'app_profile': profile, 'union': union, 'no_manual': total - manual,
            'manual_and_profile_overlap': both, 'neither_manual_nor_profile': total - union,
            'followUp': subset,
        })

    fields = {
        'universities_in_analysis_denominator': 'universities',
        'eligible_manual_routes': 'eligible_manual_including_holds_universities',
        'separate_app_profile_routes': 'Android_onboarding_universities',
        'unique_universities_with_any_manual_or_app_profile_route': 'inclusive_union',
        'manual_and_profile_overlap': 'eligible_manual_and_onboarding',
        'manual_only': 'eligible_manual_without_onboarding',
        'profile_only': 'onboarding_without_any_eligible_manual',
        'neither_manual_nor_profile': 'without_verified_eligible_route',
    }
    counts = {key: sum(c[field] for c in cohort) for key, field in fields.items()}
    assert all(counts[key] == region[field] for key, field in fields.items())
    counts['no_eligible_manual_route'] = sum(r['no_manual'] for r in rows)
    counts.update({key: sum(r[key] for r in rows) for key in categories})
    payload = {
        'reviewDate': released['date'], 'publicationDate': date,
        'coverageUnit': 'Distinct uniRank roster entries with documented Android routes. '
                        'Historical aliases and predecessor institutions retain their original sampling units.',
        'counts': counts, 'coveragePercent': region['coverage_percent'],
        'categories': categories, 'followUp': review,
        'strictReview': {
            'reviewDate': '2026-11-02', 'scope': 'Historical missing-case audit only.',
            'baselineTargets': 1171, 'documented': 1171,
            'recordsIncludingSupplementary': 1179, 'queryGaps': 0,
        },
        'limitations': 'Coverage counts each institution once across eligible manual and app or profile routes. '
                       'Identity categories count classified manual guide observations. '
                       'Missing guides, access errors and captive portals stay outside those categories. '
                       'No public guide was found for some schools whose Wi-Fi service was documented.',
        'countries': rows,
    }
    target = repo / 'data' / 'africa-review-summary.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return payload
