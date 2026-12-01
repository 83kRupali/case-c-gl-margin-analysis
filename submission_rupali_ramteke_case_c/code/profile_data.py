import pandas as pd
import os

# 1. Folder paths set karna (taaki script kisi bhi folder se run ho sake)
current_folder = os.path.dirname(__file__)
main_folder = os.path.abspath(os.path.join(current_folder, "..", ".."))
input_folder = os.path.join(main_folder, "input_data")

# 2. Saari 5 CSV files load karna
accounts = pd.read_csv(f"{input_folder}/chart_of_accounts.csv")
companies = pd.read_csv(f"{input_folder}/company_codes.csv")
cost_centers = pd.read_csv(f"{input_folder}/cost_centers.csv")
fx_rates = pd.read_csv(f"{input_folder}/fx_rates.csv")
gl_data = pd.read_csv(f"{input_folder}/gl_journal_lines.csv", dtype=str)

# 3. Har file mein total rows aur exact duplicate rows check karna
print("=== 1. ROW COUNTS & DUPLICATES ===")
files_list = [
    ("COA", accounts),
    ("Company", companies),
    ("CostCenter", cost_centers),
    ("FX", fx_rates),
    ("GL", gl_data)
]

for file_name, df in files_list:
    print(f"{file_name}: {len(df)} rows | Exact duplicates: {df.duplicated().sum()}")

# 4. Chart of Accounts ke unique values check karna (spelling ya capital/small letter ki gadbadi pakadne ke liye)
print("\n=== 2. CHART OF ACCOUNTS UNIQUE VALUES ===")
print("fs_line:", accounts['fs_line'].unique())
print("account_type:", accounts['account_type'].unique())
print("is_intercompany:", accounts['is_intercompany'].unique())

# 5. GL table mein blank (Null) values aur categories check karna
print("\n=== 3. GL NULLS & UNIQUE VALUES ===")
null_counts = gl_data.isnull().sum()
print(null_counts[null_counts > 0])  # Sirf wahi columns print karna jisme blank values hain

print("fiscal_period:", gl_data['fiscal_period'].unique())
print("currency:", gl_data['currency'].unique())
print("source:", gl_data['source'].unique())

# 6. Referential Integrity Check (kya GL table ke codes master tables mein exist karte hain?)
print("\n=== 4. REFERENTIAL INTEGRITY ===")
missing_gl = set(gl_data['gl_account'].dropna()) - set(accounts['gl_account'].astype(str))
missing_comp = set(gl_data['company_code'].dropna()) - set(companies['company_code'].astype(str))
missing_cc = set(gl_data['cost_center'].dropna()) - set(cost_centers['cost_center'].astype(str))

print("Unmatched GL accounts:", missing_gl)
print("Unmatched Company codes:", missing_comp)
print("Unmatched Cost centers:", missing_cc)

# 7. FX Rates table mein currencies, mahine, aur zero/negative values check karna
print("\n=== 5. FX RATES CHECK ===")
print("Currencies in FX:", fx_rates['from_currency'].unique(), "-> To:", fx_rates['to_currency'].unique())
print("Months in FX:", sorted(fx_rates['rate_month'].unique()))

bad_fx = fx_rates[fx_rates['avg_rate'].isnull() | (fx_rates['avg_rate'] <= 0)]
print("Null/Zero/Negative FX:", bad_fx)




