import os
import pandas as pd

# 1. Folder paths set karna (taaki script kisi bhi folder se run ho sake)
current_folder = os.path.dirname(__file__)
main_folder = os.path.abspath(os.path.join(current_folder, "..", ".."))
input_folder = os.path.join(main_folder, "input_data")

# 2. Saari CSV files ko text (string) format mein load karna
accounts = pd.read_csv(os.path.join(input_folder, "chart_of_accounts.csv"), dtype=str)
companies = pd.read_csv(os.path.join(input_folder, "company_codes.csv"), dtype=str)
fx_rates = pd.read_csv(os.path.join(input_folder, "fx_rates.csv"), dtype=str)
gl_data = pd.read_csv(os.path.join(input_folder, "gl_journal_lines.csv"), dtype=str)

# 3. FX Rates table mein duplicate aur galat rates check karna
print("=== 1. FX RATES DUPLICATES & ALL ROWS ===")

# Check karna ki kisi mahine aur currency ke liye ek se zyada FX rate toh nahi hain
duplicate_fx = fx_rates[fx_rates.duplicated(subset=['rate_month', 'from_currency'], keep=False)]
print("Duplicate FX rows:")
print(duplicate_fx.sort_values(['from_currency', 'rate_month']))

# 2026 ke saare FX rates print karna (taaki inverted rate jaise INR 73.828 dikh jaye)
print("\n2026 ke saare FX rates:")
fx_2026 = fx_rates[fx_rates['rate_month'] >= '2026-01'].sort_values(['from_currency', 'rate_month'])
print(fx_2026.to_string(index=False))

# 4. Electrical Global ka April (2026-04) revenue spike check karna
print("\n=== 2. ELECTRICAL GLOBAL APRIL SPIKE CHECK ===")

# Electrical Global segment ki saari companies nikalna
eg_companies = companies[companies['segment'] == 'Electrical Global']
eg_codes = eg_companies['company_code'].tolist()
print("Electrical Global ki companies:\n", eg_companies[['company_code', 'entity_name', 'local_currency']])

# April 2026 ka Electrical Global data filter karna aur amounts ko number banana
eg_april = gl_data[(gl_data['company_code'].isin(eg_codes)) & (gl_data['fiscal_period'] == '2026-04')].copy()
eg_april['debit_num'] = pd.to_numeric(eg_april['debit_amount'], errors='coerce')
eg_april['credit_num'] = pd.to_numeric(eg_april['credit_amount'], errors='coerce')

# Sabse badi 10 entries dekhna
print("\nElectrical Global April 2026 ki top 10 badi entries:")
top_eg = eg_april.sort_values(by=['credit_num', 'debit_num'], ascending=False)
print(top_eg[['journal_id', 'company_code', 'gl_account', 'debit_num', 'credit_num', 'currency', 'source', 'line_text']].head(10).to_string(index=False))

# 5. eMobility ka March (2026-03) spike / margin dip check karna
print("\n=== 3. eMOBILITY MARCH SPIKE CHECK ===")

# eMobility segment ki companies nikalna
em_companies = companies[companies['segment'] == 'eMobility']
em_codes = em_companies['company_code'].tolist()
print("eMobility ki companies:\n", em_companies[['company_code', 'entity_name', 'local_currency']])

# March 2026 ka eMobility data filter karna
em_march = gl_data[(gl_data['company_code'].isin(em_codes)) & (gl_data['fiscal_period'] == '2026-03')].copy()
em_march['debit_num'] = pd.to_numeric(em_march['debit_amount'], errors='coerce')
em_march['credit_num'] = pd.to_numeric(em_march['credit_amount'], errors='coerce')

# Sabse badi 10 entries dekhna
print("\neMobility March 2026 ki top 10 badi entries:")
top_em = em_march.sort_values(by=['credit_num', 'debit_num'], ascending=False)
print(top_em[['journal_id', 'company_code', 'gl_account', 'debit_num', 'credit_num', 'currency', 'source', 'line_text']].head(10).to_string(index=False))

# 6. Unknown account (599999), Negative values, aur Blank currency check karna
print("\n=== 4. ACCOUNT 599999, NEGATIVE AMOUNTS & NULL CURRENCY ===")

# Account 599999 wali rows (jo Chart of Accounts mein nahi hain)
unknown_acc = gl_data[gl_data['gl_account'].str.strip() == '599999']
print("Account 599999 wali rows:\n", unknown_acc[['journal_id', 'company_code', 'fiscal_period', 'debit_amount', 'credit_amount', 'line_text']].to_string(index=False))

# Poore GL data ke debit aur credit ko number mein convert karna
gl_data['debit_num'] = pd.to_numeric(gl_data['debit_amount'], errors='coerce')
gl_data['credit_num'] = pd.to_numeric(gl_data['credit_amount'], errors='coerce')

# Negative amounts wali rows dhundhna
negative_rows = gl_data[(gl_data['debit_num'] < 0) | (gl_data['credit_num'] < 0)]
print("\nNegative amount wali rows:\n", negative_rows[['journal_id', 'company_code', 'fiscal_period', 'gl_account', 'debit_num', 'credit_num', 'line_text']].to_string(index=False))

# Jin rows mein currency missing (Null) hai
missing_currency = gl_data[gl_data['currency'].isnull()]
print("\nBlank currency wali rows:\n", missing_currency[['journal_id', 'company_code', 'fiscal_period', 'gl_account', 'debit_num', 'credit_num']].to_string(index=False))

# 7. Bade Unbalanced Journals check karna (jahan Debit aur Credit mein $1 se zyada ka farq hai)
print("\n=== 5. LARGE UNBALANCED JOURNALS (> $1) ===")
journal_totals = gl_data.groupby(['company_code', 'fiscal_period', 'journal_id'])[['debit_num', 'credit_num']].sum().reset_index()
journal_totals['difference'] = (journal_totals['debit_num'] - journal_totals['credit_num']).round(2)

unbalanced = journal_totals[journal_totals['difference'].abs() > 1]
print(unbalanced.to_string(index=False))



