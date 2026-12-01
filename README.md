# Case C — GL Margin Analysis & Month-End Close Quality Pipeline

**Candidate:** Rupali Kailas Ramteke  
**Role:** Finance Data Engineering Assessment (Case C)  
**Reporting Period:** January – June 2026  

---

## 1. Executive Summary
A reproducible Python ETL pipeline built to validate General Ledger (GL) integrity, compute USD segment Gross Margin %, and measure month-end close quality across 10 legal entities.

### Key Findings
* **Recommendation — NO-GO** on both the Electrical Global leadership callout and the eMobility pricing review:
  1. **Electrical Global April Revenue ($27.01M):** Actual April revenue declined slightly from March ($29.23M). The raw dashboard spike ($24.57B) was caused by an inverted `2026-04 INR→USD` FX rate (`73.828` instead of `1 / 73.828 = 0.013545`).
  2. **eMobility Gross Margin % (+238 bps expansion):** Gross Margin % improved from **24.33%** (Jan) to **26.71%** (Jun) after a temporary March dip (**21.36%**). Raw March figures were distorted by duplicate `2026-03 EUR→USD` FX rates and duplicate GL account `410000` records.
  3. **Trial Balance Integrity:** 56 of 60 company-periods balance within rounding (`±0.10`), while **4 journals** across `IN01` and `BR01` have material imbalances totaling `2,043,392.41` in local currency.
  4. **Month-End Close Quality:** Manual entries (`source = MANUAL`) averaged **10.20%** of total journals (401 of 3,929 journals), and **56 journals** ($1.44M total volume) were posted late (on or after the 5th calendar day of the following month).

---

## 2. Repository Structure
```text
submission_rupali_ramteke_case_c/
├── Case_C_Results.xlsx          # Completed executive summary, DQ log, KPIs, charts & AI declaration
└── code/
    ├── pipeline.py              # Single-command reproducible ETL pipeline
    ├── README.md                # Setup and execution guide
    └── output/                  # Generated clean datasets and KPI tables
        ├── clean_gl_journal_lines.csv
        ├── monthly_trial_balance.csv
        ├── segment_gross_margin.csv
        ├── close_quality.csv
        └── data_quality_log.csv
```
