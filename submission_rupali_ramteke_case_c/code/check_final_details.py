import os
import pandas as pd
import openpyxl

# 1. File paths set karna (taaki code kisi bhi folder se chal jaye)
current_folder = os.path.dirname(__file__)
main_folder = os.path.abspath(os.path.join(current_folder, "..", ".."))

input_folder = os.path.join(main_folder, "input_data")
excel_file = os.path.join(main_folder, "submission_rupali_ramteke_case_c", "Case_C_Results.xlsx")

# 2. Excel template ke saare tabs (sheets) aur cell B2 check karna
workbook = openpyxl.load_workbook(excel_file)
print("=== EXCEL TEMPLATE KE TABS ===")
for tab_name in workbook.sheetnames:
    sheet = workbook[tab_name]
    print(f"Tab ka naam: '{tab_name}' | Cell B2 mein likha hai: {sheet['B2'].value}")

# 3. CSV files load karna (sabko text/string format mein padh rahe hain taaki zeros ya format kharab na ho)
cost_centers = pd.read_csv(os.path.join(input_folder, "cost_centers.csv"), dtype=str)
gl_data = pd.read_csv(os.path.join(input_folder, "gl_journal_lines.csv"), dtype=str)
accounts = pd.read_csv(os.path.join(input_folder, "chart_of_accounts.csv"), dtype=str)

# 4. Cost Centers ka data check karna (kya koi inactive ya expired cost center use hua hai?)
print("\n=== COST CENTER CHECK ===")

# Jin cost centers ka active_flag 'Y' nahi hai unhe filter karna
inactive_cc = cost_centers[cost_centers['active_flag'].str.strip().str.upper() != 'Y']
print("Inactive cost centers ki list:")
print(inactive_cc[['cost_center', 'company_code', 'valid_from', 'valid_to', 'active_flag']].to_string(index=False))

# GL data ko cost_centers table ke saath join karna
gl_with_cc = gl_data[gl_data['cost_center'].notnull()].merge(
    cost_centers, on='cost_center', how='left', suffixes=('_gl', '_cc')
)

# Check 1: Kitni rows mein inactive cost center use hua hai
inactive_used = gl_with_cc[gl_with_cc['active_flag'].str.strip().str.upper() != 'Y']
print("Inactive cost center wali GL rows:", len(inactive_used))

# Check 2: Kya GL ki company aur Cost Center ki company alag hai?
wrong_company = gl_with_cc[gl_with_cc['company_code_gl'].str.strip() != gl_with_cc['company_code_cc'].str.strip()]
print("Company mismatch wali GL rows:", len(wrong_company))

# Check 3: Kya posting_date, valid_from aur valid_to ke bahar hai?
gl_with_cc['post_date'] = pd.to_datetime(gl_with_cc['posting_date'], errors='coerce')
gl_with_cc['start_date'] = pd.to_datetime(gl_with_cc['valid_from'], errors='coerce')
gl_with_cc['end_date'] = pd.to_datetime(gl_with_cc['valid_to'], errors='coerce')

expired_rows = gl_with_cc[(gl_with_cc['post_date'] < gl_with_cc['start_date']) | (gl_with_cc['post_date'] > gl_with_cc['end_date'])]
print("Expired date ke baad post hui GL rows:", len(expired_rows))

# 5. eMobility (DE01) ka March 2026 ka data detail mein check karna
print("\n=== eMOBILITY (DE01) MARCH 2026 BREAKDOWN ===")

# Sirf DE01 company aur 2026-03 mahine ka data nikalna
de_march = gl_data[(gl_data['company_code'] == 'DE01') & (gl_data['fiscal_period'] == '2026-03')].copy()

# GL account ke aage se extra '.0' hatana aur debit/credit ko number banana
de_march['gl_clean'] = de_march['gl_account'].str.strip().str.replace(r'\.0$', '', regex=True)
de_march['debit_num'] = pd.to_numeric(de_march['debit_amount'], errors='coerce').fillna(0)
de_march['credit_num'] = pd.to_numeric(de_march['credit_amount'], errors='coerce').fillna(0)

accounts['gl_clean'] = accounts['gl_account'].str.strip()

# Account details (name, fs_line, intercompany) jodne ke liye merge karna
de_march = de_march.merge(accounts, on='gl_clean', how='left')

# Account aur source ke hisaab se total debit aur credit dekhna
summary = de_march.groupby(['gl_clean', 'account_name', 'fs_line', 'is_intercompany', 'source'])[['debit_num', 'credit_num']].sum()
print(summary.to_string())

# March mein haath se daali gayi (MANUAL) entries dekhna
print("\nDE01 2026-03 ki Manual entries:")
manual_entries = de_march[de_march['source'] == 'MANUAL']
print(manual_entries[['journal_id', 'posting_date', 'entry_timestamp', 'gl_clean', 'debit_num', 'credit_num', 'line_text']].to_string(index=False))