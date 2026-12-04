#!/usr/bin/env python3
"""
AnalystLab Africa - Week 7 (Track A, Data Analytics)
Remote Working Survey 2020 / 2021 - data cleaning pipeline.

Usage:  python clean_rws.py [input_dir] [output_dir]
Input : 2020_rws.csv, 2021_rws.csv
Output: data_clean/*.csv (wide + tidy tables for Power BI), data_quality/*.csv

Principles (from the assignment brief):
 * The two years are SEPARATE samples. Response ID is only unique within a year,
   so a surrogate key  <year>-<id>  is created. No panel/respondent matching.
 * Questions are NOT merged because column names look similar; every item carries
   a reference period and a comparability flag.
 * Structural missing (question not asked) is never treated as a negative answer.
 * Self-reported productivity is kept as perceived productivity.
"""
import re, sys
from pathlib import Path
import numpy as np
import pandas as pd

IN = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('/mnt/user-data/uploads')
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path('/mnt/user-data/outputs/week7_cleaned')
(OUT / 'data_clean').mkdir(parents=True, exist_ok=True)
(OUT / 'data_quality').mkdir(parents=True, exist_ok=True)

DQ, LOG = [], []
def dq(ds, check, detail, n, action=''):
    DQ.append(dict(dataset=ds, check=check, detail=detail, count=n, action=action))
def log(step, ds, decision, reason, n=''):
    LOG.append(dict(step=step, dataset=ds, decision=decision, reason=reason, rows_or_cells_affected=n))

# ---------------------------------------------------------------- helpers
def clean_text(x):
    if not isinstance(x, str):
        return x
    x = x.replace('\u2019', "'").replace('\u2018', "'").replace('\u00a0', ' ')
    return re.sub(r'\s+', ' ', x).strip()

def load(fn):
    raw = pd.read_csv(IN / fn)
    orig = list(raw.columns)
    raw.columns = [clean_text(c) for c in raw.columns]
    n_ws = 0
    for c in raw.columns:
        if not pd.api.types.is_numeric_dtype(raw[c]):
            before = raw[c].copy()
            raw[c] = raw[c].map(clean_text)
            n_ws += int((before.fillna('') != raw[c].fillna('')).sum())
    return raw, orig, n_ws

AGREE = {'Strongly disagree': 1, 'Somewhat disagree': 2, 'Neither agree nor disagree': 3, 'Somewhat agree': 4, 'Strongly agree': 5}
LIKELY = {'Very unlikely': 1, 'Somewhat unlikely': 2, 'Neither unlikely nor likely': 3, 'Somewhat likely': 4, 'Very likely': 5}
POSNEG = {'Strongly negative': 1, 'Somewhat negative': 2, 'Neither positive nor negative': 3, 'Somewhat positive': 4, 'Strongly positive': 5}
CHANGE = {'Significantly worsened': -2, 'Somewhat worsened': -1, 'Stayed about the same': 0, 'Somewhat improved': 1, 'Significantly improved': 2}
SCALES = {'agree': AGREE, 'likely': LIKELY, 'posneg': POSNEG, 'change': CHANGE}

def norm_label(s):
    if pd.isna(s):
        return s
    s = s.replace('Neither unlikely or likely', 'Neither unlikely nor likely')
    return s[0].upper() + s[1:].lower()

def score(series, scale):
    lab = series.map(norm_label)
    sc = lab.map(SCALES[scale])
    bad = lab[lab.notna() & sc.isna()].unique()
    return lab, sc, list(bad)

def parse_rt(s):
    """remote-time response -> (label, midpoint %, order)"""
    if pd.isna(s):
        return (np.nan, np.nan, np.nan)
    t = s.lower()
    if t.startswith('rarely or never') or 'not have preferred' in t or 'prefer not' in t:
        return ('None (0%)', 0.0, 0)
    if t.startswith('less than 10%'):
        return ('<10%', 5.0, 1)
    n = int(re.match(r'(\d+)%', t).group(1))
    return (f'{n}%', float(n), n // 10 + 1)

def rt_band(p):
    if pd.isna(p): return np.nan
    if p == 0: return 'None (0%)'
    if p <= 30: return 'Low (<10-30%)'
    if p <= 60: return 'Moderate (40-60%)'
    if p <= 90: return 'High (70-90%)'
    return 'Fully remote (100%)'

def parse_prod(s):
    if pd.isna(s):
        return (np.nan, np.nan, np.nan, np.nan)
    t = s.lower()
    if 'about same' in t:
        return ('About the same', 0.0, 'About the same', False)
    m = re.search(r'(\d+)% (more|less)', t)
    n, sgn = int(m.group(1)), (1 if m.group(2) == 'more' else -1)
    lab = f"{n}% {m.group(2)} productive"
    return (lab, float(sgn * n), 'More productive' if sgn > 0 else 'Less productive', n == 50)

def age_group(age):
    if pd.isna(age): return 'Unknown'
    for lo, hi, lab in [(0, 25, '18-24'), (25, 35, '25-34'), (35, 45, '35-44'), (45, 55, '45-54'), (55, 65, '55-64')]:
        if lo <= age < hi: return lab
    return '65+'

IND = {'Accommodation and Food': 'Accommodation and Food Services', 'Administrative and Support': 'Administrative and Support Services',
       'Rental, Hiring and Real Estate': 'Rental, Hiring and Real Estate Services', 'Financial and Insurance': 'Financial and Insurance Services',
       'Professional, Scientific and Technical': 'Professional, Scientific and Technical Services',
       'Electricity, Gas, Water and Waste': 'Electricity, Gas, Water and Waste Services', 'Arts and Recreation': 'Arts and Recreation Services'}
ORG = {'I am the only employee': 'Sole trader / only employee', 'I am a sole trader/owner-operator': 'Sole trader / only employee',
       'Between 1 and 4': '1-4 employees', 'Between 5 and 19': '5-19 employees', 'Between 20 and 199': '20-199 employees', 'More than 200': '200+ employees'}
ORG_ORDER = ['Sole trader / only employee', '1-4 employees', '5-19 employees', '20-199 employees', '200+ employees']
BARRIER = [('connectivity', 'Connectivity'), ('it equipment', 'IT equipment'), ("my organisation's software", 'Software and systems'),
           ('my workspace', 'Workspace'), ('my living situation', 'Living situation'), ("i have tasks", 'Tasks that cannot be done remotely'),
           ('my caring', 'Caring responsibilities'), ('caring', 'Caring responsibilities'), ('feeling left out', 'Feeling left out or isolated'),
           ('difficulty collaborating remotely', 'Difficulty collaborating remotely'), ('poor management', 'Poor management'),
           ('lack of motivation', 'Lack of motivation'), ('motivation', 'Lack of motivation'), ('cyber', 'Cyber security'),
           ('management discourages', 'Management discourages remote working'), ('lack of remote working skills', 'Lack of remote working skills'),
           ('extra costs', 'Extra costs'), ('my health and safety', 'Health and safety')]
def canon_barrier(x):
    for k, v in BARRIER:
        if x.lower().startswith(k):
            return v
    return x

# ---------------------------------------------------------------- load
r20, o20, ws20 = load('2020_rws.csv')
r21, o21, ws21 = load('2021_rws.csv')
log('1', '2020/2021', 'Trimmed/collapsed whitespace, normalised curly quotes in all text values and headers',
    "e.g. 'Rarely or never ' vs 'Rarely or never'; 'One  parent family'", f'{ws20} (2020) / {ws21} (2021) cells')

for ds, d, o in [('2020', r20, o20), ('2021', r21, o21)]:
    dq(ds, 'Rows', 'records', len(d)); dq(ds, 'Columns', 'columns', d.shape[1])
    dq(ds, 'Duplicate Response ID', 'within-year duplicates', int(d['Response ID'].duplicated().sum()), 'none found')
    dq(ds, 'Duplicate full rows', 'identical answers excluding Response ID', int(d.iloc[:, 1:].duplicated().sum()), 'none found')
    dq(ds, 'Response ID range', f"{d['Response ID'].min()}-{d['Response ID'].max()}", int(d['Response ID'].is_monotonic_increasing),
       'Response ID NOT a cross-year key; surrogate respondent_key created')
    dq(ds, 'Columns with any missing', 'count of columns', int((d.isna().sum() > 0).sum()))

# ================================================================ 2020 wide
def respondents_common(d, year, rows):
    return pd.DataFrame({'respondent_key': [f'{year}-{i:04d}' for i in d['Response ID']], 'survey_year': year, 'response_id': d['Response ID']})

def demo(d, year, idx):
    out = respondents_common(d, year, None)
    by = d.iloc[:, idx['birth']].astype(float)
    age = year - by
    bad = (by < 1920) | (age < 16)
    age = age.mask(bad)
    dq(str(year), 'Implausible birth year', 'birth year < 1920 (age > 100) set to missing', int(bad.sum()), 'age_group = Unknown')
    log('3', str(year), 'Birth year replaced by age_group; raw birth_year dropped from clean outputs',
        'privacy: avoid unnecessary demographic disclosure; implausible years (1900) set to Unknown', int(bad.sum()))
    out['age_group'] = age.map(age_group)
    out['age_unusual_flag'] = (age >= 75).fillna(False)
    g = d.iloc[:, idx['gender']]
    out['gender'] = g.replace({'Rather not say': 'Other / not stated', 'I would rather not say': 'Other / not stated', 'Other': 'Other / not stated'})
    log('3', str(year), "Gender: 'Rather not say' and 'Other' pooled as 'Other / not stated'", 'cells of 1-3 respondents could allow re-identification',
        int((out['gender'] == 'Other / not stated').sum()))
    ind = d.iloc[:, idx['industry']].replace(IND)
    out['industry'] = ind
    return out

w20 = demo(r20, 2020, dict(birth=1, gender=2, industry=3))
w20['industry_detail'] = r20.iloc[:, 4]
w20['occupation_major'] = r20.iloc[:, 5].str.replace(r' workers$', '', regex=True)
w20['occupation_detail'] = r20.iloc[:, 6].str.replace(r' Workers$', '', regex=True)
w20['org_size'] = r20.iloc[:, 7].map(ORG)
w20['manages_people'] = r20.iloc[:, 8]
w20['household'] = r20.iloc[:, 9]
w20['job_tenure'] = r20.iloc[:, 10]
w20['location'] = r20.iloc[:, 11]

def add_rt(w, d, idx, name):
    p = d.iloc[:, idx].map(parse_rt)
    w[name] = p.map(lambda t: t[0]); w[name + '_pct'] = p.map(lambda t: t[1]); w[name + '_order'] = p.map(lambda t: t[2])
    w[name + '_band'] = w[name + '_pct'].map(rt_band)

for idx, nm in [(12, 'remote_time_last_year'), (19, 'pref_time_last_year'), (20, 'remote_time_last_3m'), (27, 'pref_time_last_3m'), (28, 'pref_time_post_covid')]:
    add_rt(w20, r20, idx, nm)

KEYS20 = ['org_encouraged', 'org_prepared', 'remote_common', 'permission_easy', 'collaborate_easy', 'recommend']
unmapped = []
for i, k in zip(range(13, 19), KEYS20):
    lab, sc, bad = score(r20.iloc[:, i], 'agree'); w20['ly_' + k] = lab; unmapped += bad
for i, k in zip(range(21, 27), KEYS20):
    lab, sc, bad = score(r20.iloc[:, i], 'agree'); w20['l3m_' + k] = lab; unmapped += bad
for i, k in zip(range(29, 32), ['employer_encourage_more', 'employer_make_changes', 'more_choice']):
    lab, sc, bad = score(r20.iloc[:, i], 'agree'); w20['pc_' + k] = lab; unmapped += bad
assert not unmapped, unmapped

p = r20.iloc[:, 32].map(parse_prod)
w20['productivity_label'] = p.map(lambda t: t[0]); w20['productivity_pct_change'] = p.map(lambda t: t[1])
w20['productivity_category'] = p.map(lambda t: t[2]); w20['productivity_censored_50'] = p.map(lambda t: t[3])

# structural-missing flags (question routing)
w20['q_manage_asked'] = r20.iloc[:, 8].notna()
w20['q_postcovid_pref_asked'] = r20.iloc[:, 28].notna()
w20['q_agree_ly_asked'] = r20.iloc[:, 13].notna()
w20['q_agree_l3m_asked'] = r20.iloc[:, 21].notna()

# ================================================================ time use (both years)
ACT = ['Preparing for work and commuting', 'Working', 'Personal and family time', 'Caring and domestic responsibilities']
def time_cols(d, year):
    res = {}
    for daytype, rng, key in (('Workplace day', range(33, 37), 'wp'), ('Remote day', range(37, 41), 'rem')) if year == 2020 else \
                             (('Workplace day', range(37, 42), 'wp'), ('Remote day', range(42, 47), 'rem')):
        for i in rng:
            act = d.columns[i].rsplit(' - ', 1)[1]
            res[(key, act)] = i
    return res

def build_time(w, d, year):
    tc = time_cols(d, year)
    for key in ('wp', 'rem'):
        cols = {a: i for (k, a), i in tc.items() if k == key}
        sub = pd.DataFrame({a: d.iloc[:, i] for a, i in cols.items()})
        for a in sub.columns:
            w[f'hrs_{key}_{re.sub(r"[^a-z]+", "_", a.lower()).strip("_")}'] = sub[a]
        complete = sub.notna().all(axis=1)
        rng_bad = ((sub < 0) | (sub > 24)).any(axis=1)
        s = sub.sum(axis=1, min_count=len(sub.columns))
        over = s > 24.1
        notsum = (s - 24).abs() > 0.1 if year == 2021 else pd.Series(False, index=d.index)
        flag = pd.Series('ok', index=d.index)
        flag[notsum & complete] = 'sum_not_24'
        flag[over & complete] = 'sum_exceeds_24'
        flag[rng_bad] = 'value_out_of_range'
        flag[~complete] = 'incomplete'
        w[f'time_{key}_block_status'] = flag
        w[f'time_{key}_block_valid'] = flag.eq('ok')
        w[f'time_{key}_implausible_work'] = sub['Working'] > 16
        nm = 'workplace-day' if key == 'wp' else 'remote-day'
        dq(str(year), f'Time use {nm} block', 'status counts: ' + ', '.join(f'{k}={v}' for k, v in flag.value_counts().items()), int((flag != 'ok').sum()),
           'blocks not ok excluded from fact_time_allocation (values kept in wide file)')
        dq(str(year), f'Time use {nm} Working > 16h', 'implausibly long working day (flagged, not removed)', int((sub['Working'] > 16).sum()))
build_time(w20, r20, 2020)
log('4', '2020', 'Time-use blocks validated: values <0 or >24 and row totals >24h flagged; invalid blocks excluded from fact_time_allocation',
    'workplace Working max 60h, Caring min -1h; 2020 has no Sleep so totals cannot be forced to 24h', int((~w20['time_wp_block_valid']).sum() + (~w20['time_rem_block_valid']).sum()))

# ================================================================ 2021 wide
w21 = demo(r21, 2021, dict(birth=1, gender=2, industry=4))
occ = r21.iloc[:, 5].str.split(' - ', n=1, expand=True)
w21['occupation_major'] = occ[0].str.replace(r' workers$', '', regex=True)
w21['occupation_detail'] = occ[1].str.replace(r' Workers$', '', regex=True)
w21['org_size'] = r21.iloc[:, 6].map(ORG)
w21['household'] = r21.iloc[:, 7]
w21['job_tenure'] = r21.iloc[:, 3]
w21['location'] = r21.iloc[:, 8]
w21['manages_people'] = r21.iloc[:, 96]
for idx, nm in [(9, 'remote_time_q4_2020'), (10, 'pref_time_q4_2020'), (11, 'remote_time_ytd_2021'), (12, 'pref_time_ytd_2021'), (13, 'pref_time_post_covid'),
                (16, 'hybrid_freq_actual'), (17, 'hybrid_freq_preferred'), (19, 'required_workplace_share')]:
    add_rt(w21, r21, idx, nm)
w21['policy_changed_since_covid'] = r21.iloc[:, 14]
w21['worked_hybrid_6m'] = r21.iloc[:, 15]
w21['employer_requires_attendance'] = r21.iloc[:, 18]
w21['most_supportive_of_remote'] = r21.iloc[:, 33].replace({'My direct manger(s)': 'My direct manager(s)'})
log('5', '2021', "Typo fixed: 'My direct manger(s)' -> 'My direct manager(s)'", 'spelling', int((r21.iloc[:, 33] == 'My direct manger(s)').sum()))
w21['employees_work_remotely'] = r21.iloc[:, 97]
unmapped = []
def put(w, d, i, name, scale):
    lab, sc, bad = score(d.iloc[:, i], scale); w[name] = lab; unmapped.extend(bad)
for i, k in zip(range(20, 24), ['policy_suits_me', 'choose_how_much', 'choose_which_days', 'manager_discretion']): put(w21, r21, i, 'pol_' + k, 'agree')
put(w21, r21, 24, 'policy_feeling', 'posneg'); put(w21, r21, 32, 'remote_working_for_employer', 'posneg')
for i, k in zip(range(25, 32), ['org_encouraged', 'org_prepared', 'remote_common', 'permission_easy', 'collaborate_easy', 'promotion_reduced', 'regular_breaks']):
    put(w21, r21, i, 'l6m_' + k, 'agree')
for i, k in zip(range(34, 37), ['employer_encourage_more', 'employer_make_changes', 'more_choice']): put(w21, r21, i, 'pc_' + k, 'likely')
for i, k in zip(range(93, 96), ['feel_better_remote', 'more_active_remote', 'feel_better_seeing_colleagues']): put(w21, r21, i, 'wb_' + k, 'agree')
MK = ['discretion', 'retain', 'recruit', 'team_works_well', 'easy_manage', 'manage_poor_performers', 'well_prepared', 'focus_results', 'easy_contact']
for i, k in zip(range(98, 107), MK): put(w21, r21, i, 'mgr_' + k, 'agree')
assert not unmapped, unmapped
log('6', '2021', "Response labels standardised (case, 'Neither unlikely or likely' -> 'Neither unlikely nor likely') and given 1-5 scores in long tables",
    'Likert scales had inconsistent capitalisation/wording; 2020 post-COVID statements use agree labels, 2021 uses likelihood labels')
for i, nm in [(107, 'productivity'), (108, 'managed_productivity')]:
    p = r21.iloc[:, i].map(parse_prod)
    w21[nm + '_label'] = p.map(lambda t: t[0]); w21[nm + '_pct_change'] = p.map(lambda t: t[1]); w21[nm + '_category'] = p.map(lambda t: t[2]); w21[nm + '_censored_50'] = p.map(lambda t: t[3])
log('6', 'both', "Productivity text parsed to signed % (+/-10..50) and category; '(or more)/(or less|worse)' flagged as censored at 50%",
    'text responses cannot be averaged until converted; self-reported only')
w21['paycut_interested'] = r21.iloc[:, 47]
w21['paycut_max_pct'] = (r21.iloc[:, 48] * 100).round(2)
w21['paycut_gt50_flag'] = w21['paycut_max_pct'] > 50
log('6', '2021', 'Pay-cut answer converted from fraction (0.10) to percent (10)', 'brief asks for a percentage; stored as a proportion', int(r21.iloc[:, 48].notna().sum()))
dq('2021', 'Pay cut > 50%', 'extreme but possible answers (max 100%); flagged not removed', int(w21['paycut_gt50_flag'].sum()))
build_time(w21, r21, 2021)
w21['q_hybrid_followup_asked'] = r21.iloc[:, 16].notna()
w21['q_attendance_share_asked'] = r21.iloc[:, 19].notna()
w21['q_manager_block_asked'] = r21.iloc[:, 98].notna()

# barrier-change (2021)
bar_rows = []
for i in range(49, 65):
    b = canon_barrier(r21.columns[i].rsplit(' - ', 1)[1])
    lab = r21.iloc[:, i].map(norm_label)
    for k, v in zip(w21['respondent_key'], lab):
        bar_rows.append((k, 2021, b, v))
fb_change = pd.DataFrame(bar_rows, columns=['respondent_key', 'survey_year', 'barrier', 'response'])
fb_change['is_barrier'] = fb_change['response'] != 'Not a barrier for me'
fb_change['change_score'] = fb_change['response'].map(CHANGE)
fb_change['direction'] = fb_change['change_score'].map(lambda x: np.nan if pd.isna(x) else ('Improved' if x > 0 else 'Worsened' if x < 0 else 'Stayed the same'))
assert fb_change['response'].isna().sum() == 0 and set(fb_change['response']) <= set(CHANGE) | {'Not a barrier for me'}

# ================================================================ MaxDiff (best-worst) blocks
def maxdiff(d, keys, year, pairs, scale, canon=lambda x: x, label_ok_unique=True):
    rows = []; status = []
    for n, (a, b) in enumerate(pairs, 1):
        hdr = d.columns[a].split(' - ', 1)[1]
        opts = [canon(o.strip()) for o in hdr.split(' ; ')]
        most = d.iloc[:, a].map(lambda x: canon(x) if isinstance(x, str) else x); least = d.iloc[:, b].map(lambda x: canon(x) if isinstance(x, str) else x)
        inv_m = int((most.notna() & ~most.isin(opts)).sum()); inv_l = int((least.notna() & ~least.isin(opts)).sum())
        dup = len(opts) != len(set(opts))
        st = 'quarantined' if (inv_m or inv_l) else ('usable_dup_label' if dup else 'usable')
        status.append(dict(dataset=str(year), scale=scale, set_no=n, columns=f'{a}/{b}', options_in_header=len(opts),
                           distinct_options=len(set(opts)), values_not_in_header_most=inv_m, values_not_in_header_least=inv_l, status=st))
        ans = most.notna() | least.notna()
        for k, m, l in zip(keys[ans], most[ans], least[ans]):
            rows.append((k, year, scale, n, ' | '.join(opts), len(opts), m, l, st, m == l))
    long = pd.DataFrame(rows, columns=['respondent_key', 'survey_year', 'scale', 'set_no', 'options_shown', 'n_options_shown', 'most', 'least', 'set_status', 'same_label_most_and_least'])
    return long, pd.DataFrame(status)

def md_summary(long, d_hdr_lookup):
    out = []
    use = long[long['set_status'].str.startswith('usable')]
    for (yr, sc), g in use.groupby(['survey_year', 'scale']):
        recs = {}
        for _, r in g.iterrows():
            for o in r['options_shown'].split(' | '):
                recs.setdefault(o, [0, 0, 0]); recs[o][0] += 1
            recs.setdefault(r['most'], [0, 0, 0]); recs[r['most']][1] += 1
            recs.setdefault(r['least'], [0, 0, 0]); recs[r['least']][2] += 1
        for o, (sh, mo, le) in recs.items():
            out.append(dict(survey_year=yr, scale=sc, option=o, times_shown=sh, times_most=mo, times_least=le,
                            pct_most=round(100 * mo / sh, 2), pct_least=round(100 * le / sh, 2), best_worst_score=round((mo - le) / sh, 4)))
    return pd.DataFrame(out)

keys20 = w20['respondent_key']; keys21 = w21['respondent_key']
bar20, st_b20 = maxdiff(r20, keys20, 2020, [(i, i + 1) for i in range(41, 61, 2)], 'Remote-working barrier: most/least significant', canon_barrier)
asp20, st_a20 = maxdiff(r20, keys20, 2020, [(i, i + 1) for i in range(61, 73, 2)], 'Aspect of remote working: best/worst')
wrk21, st_w21 = maxdiff(r21, keys21, 2021, [(i, i + 1) for i in range(65, 93, 2)], 'Workplace barrier (remote colleagues): biggest/smallest')
md_status = pd.concat([st_b20, st_a20, st_w21])
md_status.to_csv(OUT / 'data_quality/maxdiff_set_validation.csv', index=False)
for _, r in md_status[md_status.status != 'usable'].iterrows():
    dq(r.dataset, 'Best-worst set ' + r.status, f"{r.scale} set {r.set_no} (cols {r.columns}); values outside header: most={r.values_not_in_header_most}, least={r.values_not_in_header_least}; "
       f"header lists {r.options_in_header} options but {r.distinct_options} distinct",
       int(r.values_not_in_header_most + r.values_not_in_header_least) if r.status == 'quarantined' else int(r.options_in_header - r.distinct_options),
       'quarantined sets excluded from summaries' if r.status == 'quarantined' else "duplicate option label ('Lack of motivation' listed twice): same-label most/least allowed; counted by occurrence")
log('7', '2020', 'Best-worst barrier sets 8-10 (columns 55-60) quarantined', "'most' columns contain options that are not in their own header (headers/values misaligned); cannot be repaired reliably", 3)
fb_md = pd.concat([bar20, asp20, wrk21], ignore_index=True)
md_sum = md_summary(fb_md, None)

# ================================================================ tidy fact tables
def kind_long(w, year, cols, qid_prefix=''):
    pass

ITEMS = []  # question dictionary + likert long
def add_items(year, w, d, specs):
    for col, i, stmt, topic, ref, scale, comp in specs:
        ITEMS.append(dict(year=year, col=col, idx=i, statement=stmt, topic=topic, ref=ref, scale=scale, comp=comp))
S_ORG = 'Organisational support'
def spec20():
    stm = dict(org_encouraged='My organisation encouraged people to work remotely', org_prepared='My organisation was well prepared for me to work remotely',
               remote_common='It was common for people in my organisation to work remotely', permission_easy='It was easy to get permission to work remotely',
               collaborate_easy='I could easily collaborate with colleagues when working remotely', recommend='I would recommend remote working to others')
    topic = dict(org_encouraged=S_ORG, org_prepared=S_ORG, remote_common=S_ORG, permission_easy=S_ORG, collaborate_easy='Collaboration', recommend='Recommendation')
    out = []
    for pre, ref in (('ly_', 'Last year (2020 wording)'), ('l3m_', 'Last 3 months (2020 wording)')):
        for k in KEYS20:
            comp = 'Caveat - different reference period (2020 last year / last 3 months vs 2021 last 6 months)' if k != 'recommend' else 'No - 2020 only'
            out.append((pre + k, None, stm[k], topic[k], ref, 'agree', comp))
    for k, s in [('employer_encourage_more', 'My employer would encourage more remote working'), ('employer_make_changes', 'My employer would make changes to support remote working'),
                 ('more_choice', 'I would have more choice about whether I work remotely')]:
        out.append(('pc_' + k, None, s, 'Post-COVID outlook', 'Hypothetical: COVID-19 cured', 'agree',
                    'Caveat - same statements, but 2020 answered on agree/disagree labels and 2021 on likely/unlikely labels'))
    return out
def spec21():
    out = []
    stm = dict(org_encouraged='My organisation encouraged people to work remotely', org_prepared='My organisation was well prepared for me to work remotely',
               remote_common='It was common for people in my organisation to work remotely', permission_easy='It was easy to get permission to work remotely',
               collaborate_easy='I could easily collaborate with colleagues when working remotely', promotion_reduced='Working remotely reduces my chances of promotion',
               regular_breaks='I take more regular breaks while working remotely')
    topic = dict(org_encouraged=S_ORG, org_prepared=S_ORG, remote_common=S_ORG, permission_easy=S_ORG, collaborate_easy='Collaboration', promotion_reduced='Career', regular_breaks='Wellbeing')
    for k, s in stm.items():
        comp = 'Caveat - different reference period (2020 last year / last 3 months vs 2021 last 6 months)' if k in KEYS20 else 'No - 2021 only'
        out.append(('l6m_' + k, None, s, topic[k], 'Last 6 months', 'agree', comp))
    for k, s in [('policy_suits_me', "My employer's remote working policy suits me"), ('choose_how_much', 'I get to choose how much work I do remotely'),
                 ('choose_which_days', 'I choose which days I work remotely'), ('manager_discretion', 'My direct manager has discretion to allow or deny remote work')]:
        out.append(('pol_' + k, None, s, 'Employer policy', 'Current', 'agree', 'No - 2021 only'))
    out.append(('policy_feeling', None, "How do you feel about your employer's remote working policy?", 'Employer policy', 'Current', 'posneg', 'No - 2021 only'))
    out.append(('remote_working_for_employer', None, 'Is remote working a positive or negative for your employer?', 'Employer policy', 'Current', 'posneg', 'No - 2021 only'))
    for k, s in [('employer_encourage_more', 'My employer would encourage more remote working'), ('employer_make_changes', 'My employer would make changes to support remote working'),
                 ('more_choice', 'I would have more choice about whether I work remotely')]:
        out.append(('pc_' + k, None, s, 'Post-COVID outlook', 'Hypothetical: COVID-19 cured', 'likely',
                    'Caveat - same statements, but 2020 answered on agree/disagree labels and 2021 on likely/unlikely labels'))
    for k, s in [('feel_better_remote', 'On days when I work remotely I feel better'), ('more_active_remote', 'On days when I work remotely I am more active'),
                 ('feel_better_seeing_colleagues', 'I feel better on days when I see my colleagues in person')]:
        out.append(('wb_' + k, None, s, 'Wellbeing', 'This year', 'agree', 'No - 2021 only'))
    mst = ['I have discretion to offer or deny remote work to employees I manage', 'Offering remote work helps me retain employees', 'Offering remote work helps me to recruit employees',
           'My team works well together when they work remotely', 'I find it easy to manage employees remotely', 'I find it easy to manage poor performers remotely',
           'I feel well-prepared to manage employees remotely', 'Managing people remotely makes me more focused on results', 'I find it easy to contact my employees when they work remotely']
    for k, s in zip(MK, mst):
        out.append(('mgr_' + k, None, s, 'Manager perspective', 'Current (managers whose staff work remotely)', 'agree', 'No - 2021 only'))
    return out

likert_parts = []
dim_q = []
for year, w, spec in ((2020, w20, spec20()), (2021, w21, spec21())):
    for col, _, stmt, topic, ref, scale, comp in spec:
        lab = w[col]
        sc = lab.map(SCALES[scale])
        part = pd.DataFrame({'respondent_key': w['respondent_key'], 'survey_year': year, 'question_id': f'{year}_{col}', 'response': lab, 'score_1_5': sc})
        likert_parts.append(part.dropna(subset=['response']))
        dim_q.append(dict(question_id=f'{year}_{col}', survey_year=year, clean_column=col, statement=stmt, topic=topic, reference_period=ref,
                          response_scale={'agree': 'Strongly disagree..Strongly agree', 'likely': 'Very unlikely..Very likely', 'posneg': 'Strongly negative..Strongly positive'}[scale],
                          n_answered=int(lab.notna().sum()), n_not_answered=int(lab.isna().sum()), comparable_across_years=comp))
fact_likert = pd.concat(likert_parts, ignore_index=True)
dim_question = pd.DataFrame(dim_q)

# remote-time fact
RT_DEF = [(2020, w20, 'Actual', 'Last year (2020 wording)', 'remote_time_last_year', 'No - different reference period'),
          (2020, w20, 'Preferred', 'Last year (2020 wording)', 'pref_time_last_year', 'No - different reference period'),
          (2020, w20, 'Actual', 'Last 3 months (2020 wording)', 'remote_time_last_3m', 'No - different reference period'),
          (2020, w20, 'Preferred', 'Last 3 months (2020 wording)', 'pref_time_last_3m', 'No - different reference period'),
          (2020, w20, 'Preferred', 'Post-COVID (hypothetical)', 'pref_time_post_covid', 'Yes - same wording (2020 asked of Response IDs 1-1371 only)'),
          (2021, w21, 'Actual', 'Oct-Dec 2020', 'remote_time_q4_2020', 'No - different reference period'),
          (2021, w21, 'Preferred', 'Oct-Dec 2020', 'pref_time_q4_2020', 'No - different reference period'),
          (2021, w21, 'Actual', 'Year to date 2021', 'remote_time_ytd_2021', 'No - different reference period'),
          (2021, w21, 'Preferred', 'Year to date 2021', 'pref_time_ytd_2021', 'No - different reference period'),
          (2021, w21, 'Preferred', 'Post-COVID (hypothetical)', 'pref_time_post_covid', 'Yes - same wording (2020 asked of Response IDs 1-1371 only)')]
rt_parts = []
for yr, w, kind, ref, col, comp in RT_DEF:
    t = pd.DataFrame({'respondent_key': w['respondent_key'], 'survey_year': yr, 'measure': kind, 'reference_period': ref, 'response': w[col],
                      'remote_pct_midpoint': w[col + '_pct'], 'sort_order': w[col + '_order'], 'remote_band': w[col + '_band'], 'comparable_across_years': comp})
    rt_parts.append(t.dropna(subset=['response']))
    dim_q.append(dict(question_id=f'{yr}_{col}', survey_year=yr, clean_column=col, statement=f'Share of work time remote ({kind.lower()})', topic='Remote-working time',
                      reference_period=ref, response_scale='None/<10%/10%..100% (midpoint % derived; <10% = 5)', n_answered=int(w[col].notna().sum()),
                      n_not_answered=int(w[col].isna().sum()), comparable_across_years=comp))
fact_rt = pd.concat(rt_parts, ignore_index=True)
dim_question = pd.DataFrame(dim_q)

# productivity fact
prod_parts = []
for yr, w, col, tgt in [(2020, w20, 'productivity', 'Self (when working remotely)'), (2021, w21, 'productivity', 'Self (when working remotely)'),
                        (2021, w21, 'managed_productivity', 'Employees managed (manager view, 2021 only)')]:
    t = pd.DataFrame({'respondent_key': w['respondent_key'], 'survey_year': yr, 'target': tgt, 'perceived_productivity': w[col + '_label'],
                      'pct_change_vs_workplace': w[col + '_pct_change'], 'category': w[col + '_category'] if col + '_category' in w else w['productivity_category'],
                      'censored_at_50': w[col + '_censored_50']})
    prod_parts.append(t.dropna(subset=['perceived_productivity']))
fact_prod = pd.concat(prod_parts, ignore_index=True)
fact_prod['note'] = 'SELF-REPORTED / PERCEIVED productivity - not measured output'

# time-allocation fact
ta = []
for yr, w, d in ((2020, w20, r20), (2021, w21, r21)):
    tc = time_cols(d, yr)
    for (key, act), i in tc.items():
        valid = w[f'time_{key}_block_valid']
        t = pd.DataFrame({'respondent_key': w['respondent_key'], 'survey_year': yr, 'day_type': 'Workplace day' if key == 'wp' else 'Remote day', 'activity': act,
                          'hours': d.iloc[:, i]})[valid]
        t['comparable_across_years'] = 'No - 2021 only (not asked in 2020)' if act == 'Sleep' else 'Yes - with caveat (2021 wording adds "this year" and a 24h-sum instruction)'
        ta.append(t)
fact_time = pd.concat(ta, ignore_index=True)

# dimension: respondents
dim_cols = ['respondent_key', 'survey_year', 'response_id', 'age_group', 'age_unusual_flag', 'gender', 'industry', 'occupation_major', 'occupation_detail',
            'org_size', 'household', 'job_tenure', 'location', 'manages_people']
dim_resp = pd.concat([w20[dim_cols + ['industry_detail']], w21[dim_cols]], ignore_index=True)
dim_resp['org_size_order'] = dim_resp['org_size'].map({v: i for i, v in enumerate(ORG_ORDER)})
dim_resp['manages_people'] = dim_resp['manages_people'].fillna('Not asked')
dim_resp['industry_detail'] = dim_resp['industry_detail'].fillna('Not collected (2021)')
log('8', 'both', "Harmonised categories: industry (7 names unified, 'Services' suffix), occupation (major/detail split in 2021, ' workers' suffix removed), org size ('only employee' and 'sole trader' pooled)",
    'same concept, different labels across years (check in dq: industry/occupation sets after harmonisation)')
dq('both', 'Industry labels after harmonisation', f"2020={w20.industry.nunique()} 2021={w21.industry.nunique()} common={len(set(w20.industry) & set(w21.industry))}", len(set(w20.industry) ^ set(w21.industry)), '0 = identical sets')
dq('both', 'Occupation major after harmonisation', f"2020={w20.occupation_major.nunique()} 2021={w21.occupation_major.nunique()}", len(set(w20.occupation_major) ^ set(w21.occupation_major)), '0 = identical sets')
dq('both', 'Occupation detail after harmonisation', f"only 2020={sorted(set(w20.occupation_detail) - set(w21.occupation_detail))}; only 2021={sorted(set(w21.occupation_detail) - set(w20.occupation_detail))}",
   len(set(w20.occupation_detail) ^ set(w21.occupation_detail)), 'detail categories differ slightly; use occupation_major for cross-year comparison')

# 2021 policy & hybrid wide (single-row-per-respondent table)
pol_cols = ['respondent_key', 'survey_year', 'policy_changed_since_covid', 'worked_hybrid_6m', 'hybrid_freq_actual', 'hybrid_freq_actual_pct', 'hybrid_freq_preferred',
            'hybrid_freq_preferred_pct', 'employer_requires_attendance', 'required_workplace_share', 'required_workplace_share_pct', 'policy_feeling',
            'remote_working_for_employer', 'most_supportive_of_remote', 'paycut_interested', 'paycut_max_pct', 'paycut_gt50_flag',
            'q_hybrid_followup_asked', 'q_attendance_share_asked']
fact_policy = w21[pol_cols].copy()
fact_mgr = w21[['respondent_key', 'survey_year', 'manages_people', 'employees_work_remotely', 'q_manager_block_asked']].copy()

# ================================================================ missing-value register
def missing_register(ds, d, rules):
    rows = []
    for i, c in enumerate(d.columns):
        n = int(d.iloc[:, i].isna().sum())
        if n == 0: continue
        for rng, (mtype, expl) in rules.items():
            if i in rng:
                break
        else:
            mtype, expl = 'Item non-response', 'respondent skipped item (small count)'
        rows.append(dict(dataset=ds, col_index=i, column=c[:110], n_missing=n, pct_missing=round(100 * n / len(d), 1), n_answered=len(d) - n, missing_type=mtype, explanation=expl))
    return pd.DataFrame(rows)
rules20 = {range(8, 9): ('Structural (not asked)', 'Not asked of the last 136 respondents (Response IDs 1372-1507) - questionnaire change; same rows as col 28'),
           range(28, 29): ('Structural (not asked)', 'Not asked of the last 136 respondents (Response IDs 1372-1507); same rows as col 8'),
           range(13, 19): ('Structural (skip logic)', "Not asked when remote time last year = 'Rarely or never' (250 rows); NOT a negative answer"),
           range(21, 27): ('Structural (skip logic)', "Not asked when remote time in last 3 months = 'Rarely or never' (31 rows); NOT a negative answer")}
rules21 = {range(16, 18): ('Structural (skip logic)', "Only asked if worked part-day remotely (col 15 = Yes): 591 'No'"),
           range(19, 20): ('Structural (skip logic)', "Only asked if employer requires workplace attendance (col 18 = Yes): 750 No/Unsure"),
           range(48, 49): ('Structural (skip logic)', "Only asked if interested in negotiating a pay cut (col 47 = Yes): 1027 'No'"),
           range(65, 93): ('Routing unknown', '616 respondents have no answer to the 14 best-worst workplace-barrier sets; not explained by manager status, hybrid use or remote time - treat as not asked/not shown'),
           range(97, 98): ('Structural (skip logic)', 'Managers only (col 96 = Yes): 815 non-managers'),
           range(98, 107): ('Structural (skip logic)', 'Managers whose employees work remotely only: 815 non-managers + 102 managers with no remote staff = 917'),
           range(108, 109): ('Structural (skip logic)', 'Managers only: 815 non-managers')}
miss = pd.concat([missing_register('2020', r20, rules20), missing_register('2021', r21, rules21)], ignore_index=True)
for ds, d, chk in [('2020', r20, [(8, 28)]), ]:
    dq(ds, 'Structural missing alignment', 'cols 8 (manage people) and 28 (post-COVID preference) missing on identical rows = last 136 Response IDs',
       int((r20.iloc[:, 8].isna() == r20.iloc[:, 28].isna()).all()), 'Denominator for those questions = 1,371, not 1,507')
dq('2020', 'Skip-logic check', "agree statements missing exactly where remote time = 'Rarely or never' (last year, last 3 months)",
   int(((r20.iloc[:, 13].isna()) == (r20.iloc[:, 12].str.startswith('Rarely'))).all() and ((r20.iloc[:, 21].isna()) == (r20.iloc[:, 20].str.startswith('Rarely'))).all()), '1 = rule holds')
dq('2021', 'Skip-logic check', 'cols 16/17 missing iff hybrid=No; col 19 missing iff attendance policy != Yes; col 48 missing iff pay cut = No',
   int(((r21.iloc[:, 16].isna()) == (r21.iloc[:, 15] == 'No')).all() and ((r21.iloc[:, 19].isna()) == (r21.iloc[:, 18] != 'Yes')).all() and ((r21.iloc[:, 48].isna()) == (r21.iloc[:, 47] == 'No')).all()), '1 = rule holds')
dq('2021', 'Item non-response in time-use', f"{int(r21.iloc[:, 37:47].isna().any(axis=1).sum())} respondents miss at least one hours cell", int(r21.iloc[:, 37:47].isna().any(axis=1).sum()))
dq('both', 'Different survey structures', '2020 has 73 columns, 2021 has 109', 36, 'see dim_question comparable_across_years')
dq('both', 'Reference periods', "2020: last year / last 3 months; 2021: Oct-Dec 2020 / year-to-date 2021 / last 6 months", 0, 'only post-COVID preference and post-COVID statements have identical wording; no reference-period pair treated as equivalent')
dq('2020', 'Response scale mismatch', "post-COVID statements asked as 'How likely...' but answered on agree/disagree labels", 3, 'kept as agree labels; flagged Caveat vs 2021 likelihood labels')

# ================================================================ write
w20_out = w20.copy(); w21_out = w21.copy()
for nm, d in [('rws_2020_clean', w20_out), ('rws_2021_clean', w21_out)]:
    d.to_csv(OUT / f'data_clean/{nm}.csv', index=False)
tables = {'dim_respondent': dim_resp, 'dim_question': dim_question, 'fact_remote_time': fact_rt, 'fact_likert': fact_likert, 'fact_productivity': fact_prod,
          'fact_time_allocation': fact_time, 'fact_barrier_change_2021': fb_change, 'fact_bestworst_responses': fb_md, 'bestworst_summary': md_sum,
          'fact_policy_hybrid_2021': fact_policy, 'fact_manager_2021': fact_mgr}
for k, v in tables.items():
    v.to_csv(OUT / f'data_clean/{k}.csv', index=False)
pd.DataFrame(DQ).to_csv(OUT / 'data_quality/data_quality_log.csv', index=False)
pd.DataFrame(LOG).to_csv(OUT / 'data_quality/cleaning_decisions_log.csv', index=False)
miss.to_csv(OUT / 'data_quality/missing_values_register.csv', index=False)
cm = []
for ds, o in (('2020', o20), ('2021', o21)):
    for i, c in enumerate(o):
        cm.append(dict(dataset=ds, col_index=i, original_header=c.replace('\n', ' ').strip()))
pd.DataFrame(cm).to_csv(OUT / 'data_quality/original_column_index.csv', index=False)
print({k: v.shape for k, v in tables.items()}, w20_out.shape, w21_out.shape)
