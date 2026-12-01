import os
import pandas as pd
import numpy as np
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

# 1. File aur folder paths set karna (taaki script kisi bhi folder se chal jaye)
current_folder = os.path.dirname(__file__)
main_folder = os.path.abspath(os.path.join(current_folder, "..", ".."))

input_folder = os.path.join(main_folder, "input_data")
submission_folder = os.path.join(main_folder, "submission_rupali_ramteke_case_c")
output_folder = os.path.join(current_folder, "output")
os.makedirs(output_folder, exist_ok=True)

excel_path = os.path.join(submission_folder, "Case_C_Results.xlsx")

print("=== STARTING CASE C ETL PIPELINE ===")

# 2. Raw CSV files load karna (sabko text/string format mein padh rahe hain taaki formatting ya leading zeros kharab na ho)
coa_raw = pd.read_csv(os.path.join(input_folder, "chart_of_accounts.csv"), dtype=str)
comp_raw = pd.read_csv(os.path.join(input_folder, "company_codes.csv"), dtype=str)
cc_raw = pd.read_csv(os.path.join(input_folder, "cost_centers.csv"), dtype=str)
fx_raw = pd.read_csv(os.path.join(input_folder, "fx_rates.csv"), dtype=str)
gl_raw = pd.read_csv(os.path.join(input_folder, "gl_journal_lines.csv"), dtype=str)

print(f"Rows IN -> GL: {len(gl_raw)}, COA: {len(coa_raw)}, FX: {len(fx_raw)}, CC: {len(cc_raw)}, Company: {len(comp_raw)}")

# Saare data quality issues aur unke fixes record karne ke liye ek list
quality_log = []

# ==============================================================================
# 3. MASTER / DIMENSION TABLES KO CLEAN KARNA
# ==============================================================================

# 3A. Chart of Accounts clean karna
coa = coa_raw.copy()
coa['gl_account'] = coa['gl_account'].str.strip().str.replace(r'\.0$', '', regex=True)

# fs_line mein small aur capital letters ki gadbadi thi (e.g., 'revenue' vs 'Revenue'), sabko uniform banana
coa['fs_line'] = coa['fs_line'].str.strip().str.title()
coa['fs_line'] = coa['fs_line'].replace({'Sg&A': 'SG&A', 'R&D': 'R&D'})
coa['is_intercompany'] = coa['is_intercompany'].str.strip().str.upper()

# Account 410000 do baar tha, duplicate hatana taaki revenue double na ho
dup_coa_count = coa.duplicated(subset=['gl_account']).sum()
coa = coa.drop_duplicates(subset=['gl_account'], keep='first').copy()
quality_log.append([
    "chart_of_accounts",
    "Duplicate GL Account (410000) & fs_line case mismatch",
    f"{dup_coa_count} duplicate row + inconsistent casing",
    "Prevented 2x revenue inflation on 410000",
    "Standardized fs_line casing and deduplicated on gl_account (kept first)"
])

# 3B. Company Codes clean karna
comp = comp_raw.copy()
comp['company_code'] = comp['company_code'].str.strip()
comp['local_currency'] = comp['local_currency'].str.strip().str.upper()
comp['segment'] = comp['segment'].str.strip()

# 3C. Cost Centers clean karna aur validity dates ko date format mein badalna
cc = cc_raw.copy()
cc['cost_center'] = cc['cost_center'].str.strip()
cc['valid_from_dt'] = pd.to_datetime(cc['valid_from'], errors='coerce')
cc['valid_to_dt'] = pd.to_datetime(cc['valid_to'], errors='coerce')

# 3D. FX Rates clean karna
fx = fx_raw.copy()
fx['rate_month'] = fx['rate_month'].str.strip()
fx['from_currency'] = fx['from_currency'].str.strip().str.upper()
fx['to_currency'] = fx['to_currency'].str.strip().str.upper()
fx['avg_rate'] = pd.to_numeric(fx['avg_rate'], errors='coerce')

# Fix 1: April 2026 mein INR -> USD rate ulta (73.828) likha tha, usko 1/73.828 karke sahi karna
inverted_inr = (fx['from_currency'] == 'INR') & (fx['to_currency'] == 'USD') & (fx['avg_rate'] > 1)
inv_count = inverted_inr.sum()
fx.loc[inverted_inr, 'avg_rate'] = 1.0 / fx.loc[inverted_inr, 'avg_rate']
quality_log.append([
    "fx_rates",
    "Inverted INR->USD FX rate in 2026-04 (73.828)",
    f"{inv_count} row (2026-04 INR)",
    "Inflated Electrical Global Apr revenue by ~5,450x ($24.57B)",
    "Inverted rate to 1/73.828 = 0.013545"
])

# Fix 2: March 2026 mein EUR -> USD ke do rows the, unka average lekar ek banana
dup_fx_count = fx.duplicated(subset=['rate_month', 'from_currency', 'to_currency']).sum()
fx = fx.groupby(['rate_month', 'from_currency', 'to_currency'], as_index=False)['avg_rate'].mean()
quality_log.append([
    "fx_rates",
    "Duplicate 2026-03 EUR->USD FX rate rows",
    f"{dup_fx_count} duplicate row",
    "Caused Cartesian join doubling all EUR March lines (eMobility 2x)",
    "Aggregated duplicate currency-month rate using mean (1.078385)"
])

# Fix 3: May 2026 mein BRL -> USD rate missing tha, April aur June ke rate ka average lekar fill karna
brl_april = fx[(fx['from_currency'] == 'BRL') & (fx['rate_month'] == '2026-04')]['avg_rate'].values[0]
brl_june = fx[(fx['from_currency'] == 'BRL') & (fx['rate_month'] == '2026-06')]['avg_rate'].values[0]
brl_may_avg = (brl_april + brl_june) / 2.0

new_brl_row = pd.DataFrame([{
    'rate_month': '2026-05',
    'from_currency': 'BRL',
    'to_currency': 'USD',
    'avg_rate': brl_may_avg
}])
fx = pd.concat([fx, new_brl_row], ignore_index=True)
quality_log.append([
    "fx_rates",
    "Missing 2026-05 BRL->USD FX rate",
    "1 missing currency-month (affects 170 BR01 lines)",
    "Dropped ~$4.4M Vehicle May revenue due to NaN FX",
    f"Imputed 2026-05 BRL rate ({brl_may_avg:.6f}) as midpoint of Apr & Jun"
])

# ==============================================================================
# 4. MAIN GL JOURNAL LINES KO CLEAN KARNA
# ==============================================================================
gl = gl_raw.copy()

# Exact duplicate rows hatana (11,239 -> 11,229)
exact_dups = gl.duplicated().sum()
gl = gl.drop_duplicates().copy()
quality_log.append([
    "gl_journal_lines",
    "Exact duplicate journal lines",
    f"{exact_dups} rows removed (11,239 -> 11,229)",
    "Overstated ledger totals on duplicated entries",
    "Removed exact duplicate rows; preserved unique lines"
])

# Extra spaces aur GL account ke aage se '.0' hatana
gl['journal_id'] = gl['journal_id'].str.strip()
gl['line_no'] = gl['line_no'].str.strip()
gl['company_code'] = gl['company_code'].str.strip()
gl['fiscal_period'] = gl['fiscal_period'].str.strip()
gl['gl_account'] = gl['gl_account'].str.strip().str.replace(r'\.0$', '', regex=True)
gl['cost_center'] = gl['cost_center'].str.strip()
gl['source'] = gl['source'].str.strip().str.upper()

dot_zero_count = gl_raw['gl_account'].str.endswith('.0', na=False).sum()
quality_log.append([
    "gl_journal_lines",
    "Trailing '.0' formatting in gl_account",
    f"{dot_zero_count} rows",
    "Failed lookup against Chart of Accounts",
    "Stripped trailing '.0' string suffix"
])

# Debit aur credit amounts ko numbers mein convert karna
gl['debit_amount'] = pd.to_numeric(gl['debit_amount'], errors='coerce').fillna(0.0)
gl['credit_amount'] = pd.to_numeric(gl['credit_amount'], errors='coerce').fillna(0.0)

neg_count = ((gl['debit_amount'] < 0) | (gl['credit_amount'] < 0)).sum()
quality_log.append([
    "gl_journal_lines",
    "Negative values in debit_amount / credit_amount",
    f"{neg_count} rows (reversal/credit memo entries)",
    "Netted appropriately in debit-credit arithmetic",
    "Retained & flagged; applied standard accounting sign logic"
])

# Company table se join karke jahan currency blank (Null) hai wahan company ki local_currency bharna
gl = gl.merge(comp[['company_code', 'entity_name', 'local_currency', 'segment', 'region']], on='company_code', how='left')
null_curr_count = gl['currency'].isnull().sum()
gl['currency_clean'] = gl['currency'].str.strip().str.upper().fillna(gl['local_currency'])
curr_mismatch_count = (gl['currency_clean'] != gl['local_currency']).sum()
quality_log.append([
    "gl_journal_lines",
    "Null currency & foreign-currency postings",
    f"{null_curr_count} null currency; {curr_mismatch_count} non-local currency",
    "Null currency would fail FX conversion to USD",
    "Imputed null currency from company_codes.local_currency; converted using transaction currency"
])

# Chart of Accounts join karna aur unknown suspense account 599999 ko flag karna
gl = gl.merge(coa[['gl_account', 'account_name', 'account_type', 'fs_line', 'is_intercompany']], on='gl_account', how='left')
unmapped_599999 = (gl['gl_account'] == '599999').sum()
gl['fs_line'] = gl['fs_line'].fillna('Unmapped / Suspense')
gl['is_intercompany'] = gl['is_intercompany'].fillna('N')
quality_log.append([
    "gl_journal_lines",
    "Unmapped suspense account 599999",
    f"{unmapped_599999} rows ($179,356.57 local)",
    "Not in Chart of Accounts ('Unidentified bank debit - park')",
    "Flagged as 'Unmapped / Suspense'; excluded from Revenue & COGS"
])

# Cost Centers join karke check karna ki kitni entries expired cost centers par post huin
gl['posting_dt'] = pd.to_datetime(gl['posting_date'], errors='coerce')
gl = gl.merge(cc[['cost_center', 'valid_from_dt', 'valid_to_dt', 'active_flag']], on='cost_center', how='left')
expired_cc_count = ((gl['cost_center'].notnull()) & ((gl['posting_dt'] > gl['valid_to_dt']) | (gl['active_flag'] == 'N'))).sum()
quality_log.append([
    "gl_journal_lines",
    "Postings to expired/inactive cost centers",
    f"{expired_cc_count} rows posted after valid_to (2026-03-31)",
    "Governance/master-data hygiene issue (no impact on segment GM%)",
    "Flagged for Finance master-data cleanup"
])

# FX Rates join karke saare amounts ko USD mein convert karna
fx_usd = fx[fx['to_currency'] == 'USD'][['rate_month', 'from_currency', 'avg_rate']]
gl = gl.merge(fx_usd, left_on=['fiscal_period', 'currency_clean'], right_on=['rate_month', 'from_currency'], how='left')
gl['debit_usd'] = gl['debit_amount'] * gl['avg_rate']
gl['credit_usd'] = gl['credit_amount'] * gl['avg_rate']

print(f"Rows OUT -> Clean GL: {len(gl)} rows (Missing FX: {gl['avg_rate'].isnull().sum()})")

# ==============================================================================
# 5. KPI 1: TRIAL BALANCE CHECK (Har Journal aur Har Company-Month ke liye)
# ==============================================================================
journal_tb = gl.groupby(['company_code', 'fiscal_period', 'journal_id'], as_index=False)[
    ['debit_amount', 'credit_amount', 'debit_usd', 'credit_usd']
].sum()
journal_tb['diff_local'] = (journal_tb['debit_amount'] - journal_tb['credit_amount']).round(2)
journal_tb['is_unbalanced'] = journal_tb['diff_local'].abs() > 0.05  # rounding se zyada farq

tb_monthly = gl.groupby(['company_code', 'entity_name', 'segment', 'fiscal_period', 'local_currency'], as_index=False).agg(
    Total_Debit_Local=('debit_amount', 'sum'),
    Total_Credit_Local=('credit_amount', 'sum'),
    Total_Debit_USD=('debit_usd', 'sum'),
    Total_Credit_USD=('credit_usd', 'sum')
)
tb_monthly['Variance_Local'] = (tb_monthly['Total_Debit_Local'] - tb_monthly['Total_Credit_Local']).round(2)
tb_monthly['Variance_USD'] = (tb_monthly['Total_Debit_USD'] - tb_monthly['Total_Credit_USD']).round(2)
tb_monthly['Status'] = np.where(tb_monthly['Variance_Local'].abs() <= 0.10, 'Balanced (within rounding)', 'OUT OF BALANCE')

bad_journals = journal_tb[journal_tb['is_unbalanced']]
quality_log.append([
    "gl_journal_lines",
    "Materially unbalanced journals",
    f"{len(bad_journals)} journals (IN01 & BR01)",
    "Net local imbalance of 2,043,392.41 across 4 entries",
    "Flagged in Monthly Trial Balance tab; retained for audit transparency"
])

print("\n--- MATERIAL UNBALANCED JOURNALS ---")
print(bad_journals.to_string(index=False))

# ==============================================================================
# 6. KPI 2: GROSS MARGIN % BY SEGMENT AND MONTH (USD mein, Intercompany hata kar)
# ==============================================================================
non_ic_gl = gl[gl['is_intercompany'] != 'Y'].copy()

# Revenue = Credit - Debit
rev_df = non_ic_gl[non_ic_gl['fs_line'] == 'Revenue'].groupby(['segment', 'fiscal_period'], as_index=False).apply(
    lambda g: pd.Series({'Revenue_USD': (g['credit_usd'] - g['debit_usd']).sum()}), include_groups=False
)

# Cost of Sales (COGS) = Debit - Credit
cogs_df = non_ic_gl[non_ic_gl['fs_line'] == 'Cost Of Sales'].groupby(['segment', 'fiscal_period'], as_index=False).apply(
    lambda g: pd.Series({'COGS_USD': (g['debit_usd'] - g['credit_usd']).sum()}), include_groups=False
)

gm_df = pd.merge(rev_df, cogs_df, on=['segment', 'fiscal_period'], how='outer').fillna(0.0)
gm_df['Gross_Profit_USD'] = gm_df['Revenue_USD'] - gm_df['COGS_USD']
gm_df['Gross_Margin_Pct'] = np.where(gm_df['Revenue_USD'] != 0, (gm_df['Gross_Profit_USD'] / gm_df['Revenue_USD']) * 100.0, 0.0)
gm_df = gm_df.sort_values(['segment', 'fiscal_period']).reset_index(drop=True)

print("\n--- CLEAN GROSS MARGIN % BY SEGMENT & MONTH (USD) ---")
print(gm_df.to_string(index=False))

# ==============================================================================
# 7. KPI 3: MONTH-END CLOSE QUALITY (Manual % aur Late Postings)
# ==============================================================================
gl['entry_dt'] = pd.to_datetime(gl['entry_timestamp'], errors='coerce')
period_start = pd.to_datetime(gl['fiscal_period'] + '-01')

# Deadline: Agle mahine ki 5 tarikh (00:00:00) ya uske baad post hone wali entry Late hai
late_deadline = period_start + pd.DateOffset(months=1) + pd.Timedelta(days=4)
gl['is_late'] = gl['entry_dt'] >= late_deadline
gl['is_manual'] = gl['source'] == 'MANUAL'

# Journal level par summarize karna
journal_close = gl.groupby(['fiscal_period', 'journal_id'], as_index=False).agg(
    is_manual=('is_manual', 'max'),
    is_late=('is_late', 'max'),
    abs_usd=('debit_usd', 'sum')
)

close_df = journal_close.groupby('fiscal_period', as_index=False).agg(
    Total_Journals=('journal_id', 'count'),
    Manual_Journals=('is_manual', 'sum'),
    Late_Journals=('is_late', 'sum'),
    Late_Volume_USD=('abs_usd', lambda s: s[journal_close.loc[s.index, 'is_late']].sum())
)
close_df['Manual_Journal_Pct'] = (close_df['Manual_Journals'] / close_df['Total_Journals']) * 100.0
close_df['Late_Journal_Pct'] = (close_df['Late_Journals'] / close_df['Total_Journals']) * 100.0

print("\n--- CLEAN MONTH-END CLOSE QUALITY ---")
print(close_df.to_string(index=False))

# Clean CSV files output folder mein save karna
gl.to_csv(os.path.join(output_folder, "clean_gl_journal_lines.csv"), index=False)
tb_monthly.to_csv(os.path.join(output_folder, "monthly_trial_balance.csv"), index=False)
gm_df.to_csv(os.path.join(output_folder, "segment_gross_margin.csv"), index=False)
close_df.to_csv(os.path.join(output_folder, "close_quality.csv"), index=False)
pd.DataFrame(quality_log, columns=["Source_File", "Issue_Identified", "Rows_Affected", "Impact", "Treatment"]).to_csv(
    os.path.join(output_folder, "data_quality_log.csv"), index=False
)

# ==============================================================================
# 8. EXCEL WORKBOOK (Case_C_Results.xlsx) MEIN TABLES LIKHNA
# ==============================================================================
wb = openpyxl.load_workbook(excel_path)

def write_table_to_excel(sheet, df, start_row=4, start_col=2):
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for col_idx, col_name in enumerate(df.columns, start=start_col):
        cell = sheet.cell(row=start_row, column=col_idx, value=col_name)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")
    for row_idx, row_data in enumerate(df.itertuples(index=False), start=start_row + 1):
        for col_idx, value in enumerate(row_data, start=start_col):
            cell = sheet.cell(row=row_idx, column=col_idx, value=value)
            if isinstance(value, float):
                cell.number_format = '#,##0.00'

# Tab 1: Monthly Trial Balance
ws_tb = wb['Monthly Trial Balance']
ws_tb['B2'] = "Purpose: Verify monthly debit-credit trial balance across all 10 legal entities (Jan–Jun 2026) and flag out-of-balance periods."
write_table_to_excel(ws_tb, tb_monthly, start_row=4, start_col=2)

# Tab 2: Gross Margin %
ws_gm = wb['Gross Margin %']
ws_gm['B2'] = "Purpose: Track monthly USD Revenue, Cost of Sales, and Gross Margin % by business segment (excluding intercompany accounts)."
write_table_to_excel(ws_gm, gm_df, start_row=4, start_col=2)

# Chart banane ke liye Pivot table bhi niche add karna
gm_pivot = gm_df.pivot(index='fiscal_period', columns='segment', values='Gross_Margin_Pct').reset_index()
ws_gm.cell(row=37, column=2, value="Gross Margin % Trend Matrix (Segment x Month)").font = Font(bold=True, size=11)
write_table_to_excel(ws_gm, gm_pivot, start_row=38, start_col=2)

# Tab 3: Close Quality
ws_cq = wb['Close Quality']
ws_cq['B2'] = "Purpose: Measure month-end close discipline via Manual Journal % and Late Postings (on or after the 5th day of the following month)."
write_table_to_excel(ws_cq, close_df, start_row=4, start_col=2)

# Tab 4: Data Profiling & Quality
if 'Data Profiling & Quality' not in wb.sheetnames:
    ws_dq = wb.create_sheet(title='Data Profiling & Quality', index=1)
else:
    ws_dq = wb['Data Profiling & Quality']
ws_dq['B2'] = "Purpose: Audit log of all raw data quality issues discovered, row/dollar impact, and deterministic pipeline fixes applied."
dq_df = pd.DataFrame(quality_log, columns=["Source_File", "Issue_Identified", "Rows_Affected", "Business_Impact", "Pipeline_Treatment"])
write_table_to_excel(ws_dq, dq_df, start_row=4, start_col=2)

wb.save(excel_path)
print(f"\n=== SUCCESS! Updated workbook saved at: {excel_path} ===")




