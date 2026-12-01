import os
import pandas as pd
import numpy as np

# 1. File aur folder paths set karna (taaki code kisi bhi folder se run ho sake)
current_folder = os.path.dirname(__file__)
main_folder = os.path.abspath(os.path.join(current_folder, "..", ".."))
input_folder = os.path.join(main_folder, "input_data")
output_folder = os.path.join(current_folder, "output")
os.makedirs(output_folder, exist_ok=True)

# 2. Saari raw CSV files ko string (text) format mein load karna taaki formatting bugs pakde ja sakein
accounts = pd.read_csv(os.path.join(input_folder, "chart_of_accounts.csv"), dtype=str)
companies = pd.read_csv(os.path.join(input_folder, "company_codes.csv"), dtype=str)
cost_centers = pd.read_csv(os.path.join(input_folder, "cost_centers.csv"), dtype=str)
fx_rates = pd.read_csv(os.path.join(input_folder, "fx_rates.csv"), dtype=str)
gl_data = pd.read_csv(os.path.join(input_folder, "gl_journal_lines.csv"), dtype=str)

print("================ 1. DATA PROFILING & QUALITY CHECKS ================")
print("Total Raw GL Rows:", len(gl_data))
print("Exact Duplicate Rows in GL:", gl_data.duplicated().sum())
print("Duplicate (journal_id + line_no):", gl_data.duplicated(subset=['journal_id', 'line_no']).sum())

# Chart of Accounts mein spelling ya capital/small letter ki gadbadi check karna
print("\n[COA Check] Unique fs_line:", accounts['fs_line'].unique())
print("[COA Check] Unique is_intercompany:", accounts['is_intercompany'].unique())
print("[COA Check] Unique account_type:", accounts['account_type'].unique())

# GL table mein blank (Null) values aur categories check karna
print("\n[GL Null Values]:\n", gl_data.isnull().sum()[gl_data.isnull().sum() > 0])
print("[GL Unique fiscal_period]:", sorted(gl_data['fiscal_period'].dropna().unique()))
print("[GL Unique currency]:", gl_data['currency'].dropna().unique())
print("[GL Unique source]:", gl_data['source'].dropna().unique())

# Master tables ke saath unmatched codes check karna
missing_gl = set(gl_data['gl_account'].dropna().str.strip()) - set(accounts['gl_account'].str.strip())
missing_comp = set(gl_data['company_code'].dropna().str.strip()) - set(companies['company_code'].str.strip())
missing_cc = set(gl_data['cost_center'].dropna().str.strip()) - set(cost_centers['cost_center'].str.strip())

print("\n[Unmatched GL Accounts]:", missing_gl)
print("[Unmatched Company Codes]:", missing_comp)
print("[Unmatched Cost Centers]:", missing_cc)

# FX Rates table mein zero, negative ya blank rates check karna
fx_rates['rate_num'] = pd.to_numeric(fx_rates['avg_rate'], errors='coerce')
bad_fx = fx_rates[fx_rates['rate_num'].isnull() | (fx_rates['rate_num'] <= 0)]
print("\n[FX Issues - Null/Zero/Negative]:\n", bad_fx)
print("[FX Unique rate_month]:", sorted(fx_rates['rate_month'].dropna().unique()))
print("[FX Currency Pairs]:", fx_rates[['from_currency', 'to_currency']].drop_duplicates().to_dict('records'))

# GL table mein debit aur credit amounts ko numbers mein convert karke check karna
gl_data['debit_num'] = pd.to_numeric(gl_data['debit_amount'], errors='coerce')
gl_data['credit_num'] = pd.to_numeric(gl_data['credit_amount'], errors='coerce')
print("\n[GL Non-numeric Debit/Credit]:", gl_data['debit_num'].isnull().sum(), gl_data['credit_num'].isnull().sum())

negative_rows = gl_data[(gl_data['debit_num'] < 0) | (gl_data['credit_num'] < 0)]
print("[GL Negative Debit/Credit rows]:", len(negative_rows))

# Check karna ki GL ki currency aur Company master ki local_currency match karti hai ya nahi
gl_company_check = gl_data.merge(companies, on='company_code', how='left')
curr_mismatch = gl_company_check[gl_company_check['currency'].str.strip() != gl_company_check['local_currency'].str.strip()]
print(f"[Currency Mismatch vs Company Master]: {len(curr_mismatch)} rows")
if len(curr_mismatch) > 0:
    print(curr_mismatch[['journal_id', 'company_code', 'fiscal_period', 'currency', 'local_currency', 'debit_amount', 'credit_amount']].head(10))

# ==============================================================================
# 3. RAW DATA PAR TRIAL BALANCE CHECK (Debit == Credit hai ya nahi)
# ==============================================================================
gl_data['debit_clean'] = gl_data['debit_num'].fillna(0)
gl_data['credit_clean'] = gl_data['credit_num'].fillna(0)

# Har journal_id ka total debit aur credit check karna
journal_check = gl_data.groupby('journal_id')[['debit_clean', 'credit_clean']].sum()
journal_check['diff'] = (journal_check['debit_clean'] - journal_check['credit_clean']).round(2)
unbalanced_journals = journal_check[journal_check['diff'] != 0]

print(f"\n================ 2. TRIAL BALANCE CHECK ================")
print("Unbalanced Journals Count:", len(unbalanced_journals))
if len(unbalanced_journals) > 0:
    print(unbalanced_journals.head(15))

# Har company aur mahine ke hisaab se Trial Balance check karna
tb_company = gl_data.groupby(['company_code', 'fiscal_period'])[['debit_clean', 'credit_clean']].sum().reset_index()
tb_company['diff'] = (tb_company['debit_clean'] - tb_company['credit_clean']).round(2)
print("\nUnbalanced Company-Period Trial Balance:")
print(tb_company[tb_company['diff'] != 0])

# ==============================================================================
# 4. PRELIMINARY GROSS MARGIN % CALCULATION (Cleaning se pehle ka baseline)
# ==============================================================================
accounts['gl_clean'] = accounts['gl_account'].str.strip()
accounts['fs_clean'] = accounts['fs_line'].str.strip().str.title()
accounts['ic_clean'] = accounts['is_intercompany'].str.strip().str.upper()

gl_data['gl_clean'] = gl_data['gl_account'].str.strip()
gl_data['comp_clean'] = gl_data['company_code'].str.strip()
gl_data['period_clean'] = gl_data['fiscal_period'].str.strip()
gl_data['curr_clean'] = gl_data['currency'].str.strip().str.upper()

fx_rates['month_clean'] = fx_rates['rate_month'].str.strip()
fx_rates['from_clean'] = fx_rates['from_currency'].str.strip().str.upper()
fx_usd = fx_rates[fx_rates['to_currency'].str.strip().str.upper() == 'USD'].copy()

# GL data ko Accounts, Companies, aur FX Rates ke saath join karna
merged_data = (
    gl_data.merge(accounts[['gl_clean', 'account_name', 'fs_clean', 'ic_clean']], on='gl_clean', how='left')
           .merge(companies[['company_code', 'entity_name', 'segment', 'local_currency']], left_on='comp_clean', right_on='company_code', how='left')
           .merge(fx_usd[['month_clean', 'from_clean', 'rate_num']],
                  left_on=['period_clean', 'curr_clean'],
                  right_on=['month_clean', 'from_clean'], how='left')
)

print("\n[Missing FX after join]:", merged_data['rate_num'].isnull().sum())
if merged_data['rate_num'].isnull().sum() > 0:
    print(merged_data[merged_data['rate_num'].isnull()][['period_clean', 'curr_clean']].drop_duplicates())

# Local currency ko USD mein convert karna
merged_data['debit_usd'] = merged_data['debit_clean'] * merged_data['rate_num']
merged_data['credit_usd'] = merged_data['credit_clean'] * merged_data['rate_num']

# Intercompany accounts (is_intercompany == 'Y') ko exclude karna
non_ic = merged_data[merged_data['ic_clean'] != 'Y'].copy()

# Revenue = Credit - Debit, aur Cost of Sales = Debit - Credit
rev = non_ic[non_ic['fs_clean'] == 'Revenue'].groupby(['segment', 'period_clean'], as_index=False).apply(
    lambda x: pd.Series({'Revenue_USD': (x['credit_usd'] - x['debit_usd']).sum()}), include_groups=False
)
cogs = non_ic[non_ic['fs_clean'] == 'Cost Of Sales'].groupby(['segment', 'period_clean'], as_index=False).apply(
    lambda x: pd.Series({'COGS_USD': (x['debit_usd'] - x['credit_usd']).sum()}), include_groups=False
)

gm_table = pd.merge(rev, cogs, on=['segment', 'period_clean'], how='outer').fillna(0)
gm_table['Gross_Margin_USD'] = gm_table['Revenue_USD'] - gm_table['COGS_USD']
gm_table['Gross_Margin_Pct'] = np.where(gm_table['Revenue_USD'] != 0, (gm_table['Gross_Margin_USD'] / gm_table['Revenue_USD']) * 100, 0).round(2)

print("\n================ 3. PRELIMINARY GROSS MARGIN % BY SEGMENT & MONTH ================")
print(gm_table.sort_values(['segment', 'period_clean']).to_string(index=False))

# ==============================================================================
# 5. MONTH-END CLOSE QUALITY (Manual % aur Late Journals)
# ==============================================================================
gl_data['entry_dt'] = pd.to_datetime(gl_data['entry_timestamp'], errors='coerce')
print("\n[Unparsed entry_timestamp]:", gl_data['entry_dt'].isnull().sum())

# Deadline: Agle mahine ki 5 tarikh (00:00:00) ya uske baad post hone wali entry Late maani jayegi
period_start = pd.to_datetime(gl_data['period_clean'] + '-01', errors='coerce')
deadline_dt = period_start + pd.DateOffset(months=1) + pd.Timedelta(days=4)

gl_data['is_late'] = gl_data['entry_dt'] >= deadline_dt
gl_data['is_manual'] = gl_data['source'].str.strip().str.upper() == 'MANUAL'

# Har unique journal_id ke liye check karna ki woh manual hai ya late
journals = gl_data.groupby(['period_clean', 'journal_id'], as_index=False).agg(
    is_manual=('is_manual', 'max'),
    is_late=('is_late', 'max')
)

close_quality = journals.groupby('period_clean', as_index=False).agg(
    Total_Journals=('journal_id', 'count'),
    Manual_Journals=('is_manual', 'sum'),
    Late_Journals=('is_late', 'sum')
)
close_quality['Manual_Pct'] = (close_quality['Manual_Journals'] / close_quality['Total_Journals'] * 100).round(2)
close_quality['Late_Pct'] = (close_quality['Late_Journals'] / close_quality['Total_Journals'] * 100).round(2)

print("\n================ 4. MONTH-END CLOSE QUALITY ================")
print(close_quality.to_string(index=False))






