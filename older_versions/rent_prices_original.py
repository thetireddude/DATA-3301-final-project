
import pandas as pd

#load dataset
zillow_data = "datasets/City_zori_uc_sfrcondomfr_sm_month.csv"

zillow = pd.read_csv(zillow_data)

print(zillow.shape)
print(zillow.columns[:12].tolist())

# filter out 20245 and 2025 college town data

cities = [
    "San Luis Obispo",
    "Davis",
    "Chico",
    "Santa Cruz",
    "Berkeley"
]

zillow = zillow[
    (zillow["RegionName"].isin(cities)) &
    (zillow["State"] == "CA")
].copy()

print(zillow["RegionName"])


rent_2024 = [
    col for col in zillow.columns
    if col.startswith("2024-")
]

rent_2025 = [
    col for col in zillow.columns
    if col.startswith("2025-")
]

print("2024 months:", len(rent_2024))
print("2025 months:", len(rent_2025))

# calculate avg annual rent

zillow["rent_2024"] = zillow[rent_2024].mean(axis=1)

zillow["rent_2025"] = zillow[rent_2025].mean(axis=1)

print(zillow[[
    "RegionName",
    "rent_2024",
    "rent_2025"
]])

# verify all data present
zillow["months_2024"] = zillow[rent_2024].notna().sum(axis=1)
zillow["months_2025"] = zillow[rent_2025].notna().sum(axis=1)

print(zillow[[
    "RegionName",
    "months_2024",
    "months_2025"
]])

assert (zillow["months_2024"] == 12).all()
assert (zillow["months_2025"] == 12).all()
assert len(zillow) == 5

# export 

zillow_clean = zillow[[
    "RegionName",
    "rent_2024",
    "rent_2025"
]].rename(
    columns={"RegionName": "city"}
)

zillow_clean = zillow_clean.sort_values("city")

zillow_clean.to_csv(
    "zillow_cleaned.csv",
    index=False
)

print(zillow_clean)

