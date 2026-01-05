import pandas as pd
import os
import glob

output_dir = "output"
csv_files = glob.glob(os.path.join(output_dir, "*.csv"))

print(f"Found {len(csv_files)} CSV files to convert.")

for csv_file in csv_files:
    try:
        df = pd.read_csv(csv_file)
        xlsx_file = csv_file.replace('.csv', '.xlsx')
        df.to_excel(xlsx_file, index=False)
        print(f"Converted {csv_file} -> {xlsx_file}")
    except Exception as e:
        print(f"Error converting {csv_file}: {e}")
