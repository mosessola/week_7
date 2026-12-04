# Week 7 – Remote Work Intelligence · Data Cleaning (Track A)

## Run
```
python scripts/clean_rws.py <input_dir> <output_dir>     # builds everything
python scripts/validate_clean.py <input_dir> <output_dir> # 23 checks against raw
```
Needs Python 3 with pandas and numpy.

## data_clean/
| File | Grain | Use |
|---|---|---|
| `rws_2020_clean.csv`, `rws_2021_clean.csv` | 1 row / respondent | Standardised wide files (flags `q_*_asked` show routing) |
| `dim_respondent.csv` | 3,019 respondents | Demographic dimension, key `respondent_key` |
| `dim_question.csv` | 53 items | Reference period, scale, N answered, **comparability flag** |
| `fact_remote_time.csv` | respondent × measure × period | Actual/preferred remote time (midpoint %, band) |
| `fact_likert.csv` | respondent × statement | 1–5 scores; skipped respondents absent |
| `fact_productivity.csv` | respondent × target | Perceived productivity (% and category) |
| `fact_time_allocation.csv` | respondent × day type × activity | Valid blocks only |
| `fact_barrier_change_2021.csv` | respondent × barrier | Improved/worsened (16 barriers) |
| `fact_bestworst_responses.csv`, `bestworst_summary.csv` | best-worst sets | 2020 barriers/aspects, 2021 workplace barriers; check `set_status` |
| `fact_policy_hybrid_2021.csv`, `fact_manager_2021.csv` | respondent | 2021 policy, hybrid, pay-cut, manager flags |

## data_quality/
`data_quality_log.csv`, `cleaning_decisions_log.csv`, `missing_values_register.csv`, `maxdiff_set_validation.csv`, `validation_checks.csv`, `original_column_index.csv`.

## Power BI notes
Relate every fact table to `dim_respondent` on `respondent_key` (many-to-one). Add a `survey_year` slicer. Use `dim_question.comparable_across_years` to decide which visuals may place 2020 beside 2021. Percentages: divide by respondents who **answered**, never by 1,507 / 1,512.
