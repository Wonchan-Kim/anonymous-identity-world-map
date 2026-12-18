"""Reconcile the archived profile map with the adjudicated profile results."""
import csv
import json
import re


def _read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _format_totals(review, datasets):
    values = {}
    for row in _read_csv(review / "Values.csv"):
        name = {"CAT": "cat", "geteduroam": "geteduroam", "SecureW2": "securew2"}.get(row["group"])
        if not name:
            continue
        total = datasets[name]["totals"]
        counts = {key: int(row[key]) for key in ("anonymous", "realm_only", "fixed_alias")}
        assert int(row["n"]) == total["profiles"]
        assert sum(counts.values()) == int(row["examples"]) == total["exists"]
        assert int(row["other_or_absent"]) == total["missing"]
        values[name] = {**counts, "pct": row["pct"]}
    assert set(values) == set(datasets)
    return values


def _correct_profile(review, ds):
    # The same XML was classified correctly in CAT and re-read for geteduroam.
    audit = _read_csv(review / "inputs/Profile-format-audit.csv")
    corrected, = [r for r in audit if r["collection"] == "geteduroam" and r["corrected_missing_value"] == "1"]
    assert corrected["value_class"] == "anonymous"
    assert any(r["collection"] == "CAT" and r["xml_sha256"] == corrected["xml_sha256"]
               and r["value_class"] == "anonymous" for r in audit)
    suffix = "__" + corrected["source_key_hash"][:12] + ".eap-config"
    (country, record), = [(k, r) for k, rows in ds["details"].items() for r in rows
                          if r["filename"].endswith(suffix)]
    assert country == "FR" and record["school"] == "Université Gustave Eiffel"
    record.update(result="YES", label="outer_identity_exists")
    for row in ds["summary"]:
        records = ds["details"][row["country_code"]]
        n = len(records)
        assert n == row["profiles"]
        yes = sum(r["result"] == "YES" for r in records)
        assert yes + sum(r["result"] == "NO" for r in records) == n
        row.update(outer_identity_exists=yes, outer_identity_not_exists=n - yes,
                   outer_identity_exists_pct=round(yes * 100 / n, 2),
                   outer_identity_not_exists_pct=round((n - yes) * 100 / n, 2))
    n = sum(r["profiles"] for r in ds["summary"])
    yes = sum(r["outer_identity_exists"] for r in ds["summary"])
    ds["totals"].update(profiles=n, exists=yes, missing=n - yes, missing_pct=round((n - yes) * 100 / n, 2))
    return country, record["school"]


def _write_country_data(base, ds, code, school):
    country, = [s for s in ds["summary"] if s["country_code"] == code]
    path = base / "data/geteduroam_country_percentages.csv"
    rows = _read_csv(path)
    row, = [r for r in rows if r["Code"] == code]
    for column, key in [("Outer identity exists", "outer_identity_exists"),
                        ("Outer identity missing", "outer_identity_not_exists"),
                        ("Missing %", "outer_identity_not_exists_pct"),
                        ("Exists %", "outer_identity_exists_pct")]:
        row[column] = str(country[key])
    assert sum(int(r["Outer identity exists"]) for r in rows) == ds["totals"]["exists"]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    path = base / "report/README.md"
    text = path.read_text()
    totals = ds["totals"]
    text = re.sub(r"(?m)^\| geteduroam discovery verified-university subset \|.*$",
                  "| geteduroam discovery verified-university subset | {countries} | {profiles} | "
                  "{exists} | {missing} | {missing_pct}% |".format(**totals), text, count=1)
    text = re.sub(rf"(?m)^\| {country['country']} \| {code} \|.*$",
                  "| " + " | ".join(row.values()) + " |", text, count=1)
    path.write_text(text)

    # This table counts unique school names within each outcome, not profiles.
    path = base / "report/geteduroam_country_school_lists.md"
    text = path.read_text()
    begin = text.index("## " + country["country"] + "\n")
    end = text.index("\n## ", begin + 1)
    region = text[begin:end]
    for status, description in [("YES", "outer identity exists"), ("NO", "outer identity missing")]:
        names = {r["school"] for r in ds["details"][code] if r["result"] == status}
        prefix = f"- {status} / {description}: "
        region = re.sub(prefix + r"\d+", prefix + str(len(names)), region)
        header = f"### {status}: {description}\n\n"
        start = region.index(header) + len(header)
        stop = region.index("\n\n", start) if status == "YES" else len(region.rstrip("\n"))
        previous = set(region[start:stop].splitlines())
        current = {"- " + name for name in names}
        assert previous ^ current <= {"- " + school}
        region = region[:start] + "\n".join(sorted(current)) + region[stop:]
    path.write_text(text[:begin] + region + text[end:])


def revise_profiles(root, repo, profile):
    """Return the updated HTML, including the country data and format totals."""
    base = repo / "securew2"
    review = root / "output/overleaf/Review/Study-review"
    match = re.search(r"const DATASETS = (\{[^\n]*\});", profile)
    datasets = json.loads(match[1])
    discovery = datasets["geteduroam"]
    code, school = _correct_profile(review, discovery)
    formats = _format_totals(review, {**datasets, "securew2": json.loads((base / "data/securew2.json").read_text())})
    _write_country_data(base, discovery, code, school)
    encoded = json.dumps(datasets, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    profile = profile[:match.start(1)] + encoded + profile[match.end(1):]

    if 'id="profile-formats"' not in profile:
        marker = '<div class="tabs" id="profile-projection-controls">'
        profile = profile.replace(marker, '''<p class="note" id="profile-formats" style="margin:8px 24px 0" aria-live="polite"></p>
  ''' + marker, 1)
        profile = profile.replace('let currentDataset = "geteduroam";',
                                  'const PROFILE_FORMATS = {};\nlet currentDataset = "geteduroam";', 1)
        profile = profile.replace('  const adoption = name === "easyroam";', '''  const adoption = name === "easyroam";
  const formats = document.getElementById("profile-formats");
  formats.hidden = adoption;''', 1)
        profile = profile.replace('  const t = ds.totals;', '''  const t = ds.totals;
  const v = PROFILE_FORMATS[name];
  formats.innerHTML = `<strong>${fmt(t.exists)} of ${fmt(t.profiles)} profiles (${v.pct}%)</strong> store an outer identity without an account name. Formats include ${fmt(v.anonymous)} anonymous values, ${fmt(v.realm_only)} realm-only ${v.realm_only === 1 ? "value" : "values"} and ${fmt(v.fixed_alias)} fixed aliases.`;
  if (name !== "securew2") {
    formats.innerHTML += ` <a href="data/${name}_country_percentages.csv">Download country counts</a>`;
  }''', 1)
        # The public repository contains the review data and portal links.
        # It does not host the local profile XML or configuration files.
        profile = profile.replace("school-level YES/NO results and XML files.", "profile results by institution.")
        profile = profile.replace("              <th>XML</th>\n", "")
        profile = re.sub(r"    const configLink = r.config.*?(?=    const tr = document.createElement)", "", profile, count=1, flags=re.S)
        profile = profile.replace("      <td>${xml}</td>\n", "")
        profile = profile.replace("Method note: YES means", "YES means")
        profile = profile.replace("This is profile-level analysis only and does not directly claim runtime username exposure.",
                                  "Each collection counts profile records. Collections overlap. A stored setting cannot establish which identity a device transmits.")
        profile = profile.replace("This table lists all available countries for the selected dataset. Click a row to show school-level profile results.",
                                  "Select a country to view individual profile records. Some institutions have more than one record.")
    profile = re.sub(r"const PROFILE_FORMATS = .*?;\n", "const PROFILE_FORMATS = " + json.dumps(formats) + ";\n", profile, count=1)
    assert profile.count("const PROFILE_FORMATS = ") == 1 and "View XML" not in profile
    return profile
