# Week 7 – Data-Quality Assessment (Track A, Data Analytics)
Remote Working Surveys 2020 and 2021 · AnalystLab Africa

## 1. Structure
| | 2020 | 2021 |
|---|---|---|
| Records | 1,507 | 1,512 |
| Columns | 73 | 109 |
| Duplicate Response IDs | 0 | 0 |
| Duplicate answer rows | 0 | 0 |

Response ID is unique **within** each year only. A surrogate key `respondent_key = <year>-<id>` is used. The files are two independent samples (not a panel).

## 2. Issues found and what was done
| # | Issue | Evidence | Action |
|---|---|---|---|
| 1 | Stray whitespace / double spaces / curly quotes | `'Rarely or never '`, `'One  parent family'` | Trimmed and normalised every text value and header |
| 2 | Inconsistent category wording across years | Industry (7 names with/without “Services”); occupation (2020 two columns, 2021 one “Major - Detail” column, “workers” suffix); org size (“only employee” vs “sole trader/owner-operator”) | Harmonised; industry and occupation-major sets now identical in both years; org size pooled as “Sole trader / only employee” |
| 3 | Inconsistent Likert labels | `Strongly Positive` vs `Strongly agree`; `Neither unlikely or likely` | Standardised case/wording, added 1–5 scores (long tables) |
| 4 | 2020 post-COVID statements asked “how likely” but answered on agree/disagree labels | cols 29–31 | Kept as is, flagged **Caveat** vs 2021 likelihood scale |
| 5 | Implausible birth years | 2 respondents born 1900 (2020) | Set to “Unknown” age group. Raw birth year dropped (privacy), replaced by age group |
| 6 | Small gender cells | 2 / 3 / 1 respondents | Pooled to “Other / not stated” to avoid re-identification |
| 7 | Impossible time-use values (2020) | “Working” up to 60h; Caring −1h; row totals up to 120h | Blocks with value <0 or >24, or total >24h, marked invalid (workplace day 7, remote day 4) and excluded from `fact_time_allocation` |
| 8 | Incomplete time-use blocks (2021) | 30 workplace-day, 39 remote-day blocks missing a cell | Excluded from `fact_time_allocation` (values kept in wide file) |
| 9 | Working >16h in a day (flagged, not removed) | 2020: 7+7, 2021: 6+5 | `time_*_implausible_work` flag |
| 10 | Pay-cut stored as fraction; 48 answers >50% (max 100%) | col 48 | Converted to %, flagged `paycut_gt50_flag`, kept |
| 11 | Productivity stored as text | “I’m 20% more productive…” | Parsed to signed % and category; ±50% answers flagged as censored. Always labelled *self-reported/perceived* |
| 12 | Typo | `My direct manger(s)` | Corrected |
| 13 | **2020 best-worst barrier sets 8–10 are corrupted** | “most” columns 55, 57, 59 contain options not listed in their own header (1,507 / 665 / 1,003 rows) | **Quarantined**, excluded from summaries. Sets 1–7 validated |
| 14 | Duplicate option label in 2020 sets 2 and 5 | “Lack of motivation” listed twice | Same-label most/least allowed (two different items); counted per occurrence. Treat motivation results with caution |

## 3. Missing values: mostly *not asked*, not “no”
| Dataset | Question(s) | Missing | Reason | Correct denominator |
|---|---|---|---|---|
| 2020 | Manage people; post-COVID preferred remote time | 136 | Not asked of Response IDs 1372–1507 (same rows) | **1,371** |
| 2020 | Six agree statements (last year) | 250 | Skipped when remote time = Rarely/never | 1,257 |
| 2020 | Six agree statements (last 3 months) | 31 | Same rule | 1,476 |
| 2021 | Hybrid frequency actual/preferred | 591 | Never worked part-day remote | 921 |
| 2021 | Required share of time at workplace | 750 | Employer policy not “Yes” | 762 |
| 2021 | Biggest pay cut | 1,027 | Not interested in negotiating | 485 |
| 2021 | Manager questions | 815 / 917 | Non-managers (and managers with no remote staff) | 697 / 595 |
| 2021 | 14 workplace best-worst sets | 616 | Routing unknown (not explained by any other variable) | 896 |

Full list: `data_quality/missing_values_register.csv`. Skipped respondents are **absent** from the tidy fact tables, so percentages cannot treat them as negative answers.

## 4. Comparability between years
| Topic | Verdict |
|---|---|
| Post-COVID preferred remote time | **Directly comparable** (identical wording). 2020 base 1,371 |
| Productivity (self-reported) | Comparable wording |
| Demographics (industry, occupation-major, org size*, household, tenure, Metro/Regional) | Comparable after harmonisation (*sole-trader wording differs) |
| Remote time actual/preferred | **Not equivalent**: 2020 “last year” / “last 3 months” vs 2021 “Oct–Dec 2020” / “year to date 2021” |
| Five organisational-support/collaboration statements | Caveat: reference periods differ (2021 = last 6 months) |
| Time allocation | Four activities comparable with caveat; **Sleep is 2021 only** |
| Barriers | 2020 = best-worst ranking of option sets; 2021 = improved/worsened per barrier. **Different question types, not comparable** |
| Policy, hybrid, manager, pay cut, wellbeing | 2021 only |

## 5. Limitations to carry into the dashboard
Self-reported productivity ≠ measured output · association ≠ causation · samples are not shown to be nationally representative · no respondent matching, so never say individuals “changed”.

## 6. Validation
23 independent re-computations from the raw CSVs match the cleaned tables (`data_quality/validation_checks.csv`), including denominators, skip-logic handling and year filters.
