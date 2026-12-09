import pandas as pd
from pathlib import Path

# Load Zillow city-level rent data
zillow_file = Path('datasets/City_zori_uc_sfrcondomfr_sm_month.csv')
zillow = pd.read_csv(zillow_file, low_memory=False)

print('Original Zillow shape:', zillow.shape)

# Keep only the ten California college towns in our project
cities = [
    'San Luis Obispo',
    'Davis',
    'Chico',
    'Santa Cruz',
    'Berkeley',
    'Irvine',
    'San Diego',
    'Merced',
    'Sacramento',
    'Long Beach'
]

zillow = zillow[
    zillow['RegionName'].isin(cities) &
    (zillow['State'] == 'CA')
].copy()

# Check that there is exactly one record for each college town
assert len(zillow) == len(cities), 'Expected exactly ten California college towns.'
assert set(zillow['RegionName']) == set(cities), 'Some college towns are missing.'
assert zillow['RegionName'].is_unique, 'Duplicate city records found.'

# Calculate the mean of the 12 monthly rent estimates for each calendar year
# Include 2025 so 2024 can have a next-year prediction target
for year in range(2021, 2026):
    month_columns = [
        column for column in zillow.columns
        if column.startswith(f'{year}-')
    ]

    assert len(month_columns) == 12, f'Expected 12 month columns for {year}.'

    months_available = zillow[month_columns].notna().sum(axis=1)
    assert (months_available == 12).all(), (
        f'Missing monthly rent estimates for {year}: '
        f"{zillow.loc[months_available != 12, 'RegionName'].tolist()}"
    )

    zillow[f'rent_{year}'] = zillow[month_columns].mean(axis=1)

print('\nAverage monthly rents by year:')
print(zillow[['RegionName'] + [f'rent_{year}' for year in range(2021, 2026)]].round(2))

# Reshape from one row per city into one row per city-year
annual_rent = zillow[
    ['RegionName'] + [f'rent_{year}' for year in range(2021, 2026)]
].rename(columns={'RegionName': 'city'})

annual_rent = annual_rent.melt(
    id_vars='city',
    var_name='year',
    value_name='rent'
)
annual_rent['year'] = annual_rent['year'].str.replace('rent_', '', regex=False).astype(int)
annual_rent = annual_rent.sort_values(['city', 'year']).reset_index(drop=True)

# Move the following year's rent into the current year's observation
# Example: 2021 rent predicts 2022 rent for the same city
annual_rent['next_year_rent'] = annual_rent.groupby('city')['rent'].shift(-1)

# Drop 2025 predictor rows because we do not have complete 2026 target rents
annual_rent = annual_rent.dropna(subset=['rent', 'next_year_rent']).copy()

# Verify that the output has ten cities x four predictor years = 40 rows
assert len(annual_rent) == len(cities) * 4, f'Expected {len(cities) * 4} city-year observations, got {len(annual_rent)}.'
assert not annual_rent.duplicated(['city', 'year']).any(), 'Duplicate city-year records found.'
assert set(annual_rent['year']) == {2021, 2022, 2023, 2024}

# Export the cleaned rent data for merging and modeling in Colab
output_file = 'zillow_cleaned_historical.csv'
annual_rent.to_csv(output_file, index=False)

print('\nCleaned historical rent dataset:')
print(annual_rent.round(2).to_string(index=False))
print(f'\nSaved: {output_file} ({len(annual_rent)} rows)')
