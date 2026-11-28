import pandas as pd
import json

# 1. Load the Parquet file
print("Loading Parquet file...")
df = pd.read_parquet("data/landslides/gsi_landslide_inventory.parquet") # UPDATE this path if your file is named differently or in a different folder!

# 2. Print the column names (fields)
print("\n--- ACTUAL COLUMNS IN THE FILE ---")
for col in df.columns:
    print(f"- {col}")

# 3. Filter for Karnataka and get one sample record
print("\n--- SAMPLE KARNATAKA RECORD ---")
karnataka_df = df[df['STATE'] == 'Karnataka'] # Assuming 'STATE' is the column name

if len(karnataka_df) > 0:
    sample = karnataka_df.iloc[0].to_dict()
    print(json.dumps(sample, indent=2, default=str))
else:
    print("No records found for Karnataka. Here is the first record in the file instead:")
    sample = df.iloc[0].to_dict()
    print(json.dumps(sample, indent=2, default=str))