"""Clean 3 curated exports locally before uploading merged CSV to Google Colab.

Usage: python clean_local.py --input ./raw --output ./college_town_rent_clean.csv
Requires: pip install pandas openpyxl numpy

Expected files within --input:
  enrollment.csv : city, year, enrollment, on_campus_students
  housing.csv    : city, year, renter_occupied_units
  rent.csv       : city, year, rent  (OR Zillow wide city CSV renamed rent.csv)

All values must refer to a comparable city geography. Enrollment should reflect
students studying at institutions assigned to that city. On-campus STUDENT
occupancy is not the same as bed capacity; if only capacity is available, using
it as occupancy requires an explicit assumption and should be documented.
"""
import argparse
from pathlib import Path
import re
import numpy as np
import pandas as pd

CITY_ALIASES = {
    'san luis obispo': 'San Luis Obispo',
    'davis': 'Davis', 'chico': 'Chico', 'santa cruz': 'Santa Cruz',
    'berkeley': 'Berkeley', 'irvine': 'Irvine', 'riverside': 'Riverside',
    'fullerton': 'Fullerton', 'long beach': 'Long Beach', 'fresno': 'Fresno',
    'sacramento': 'Sacramento', 'san diego': 'San Diego',
    'san jose': 'San Jose', 'los angeles': 'Los Angeles',
    'san marcos': 'San Marcos', 'merced': 'Merced', 'pomona': 'Pomona',
}

def city_name(value):
    s = re.sub(r'\s+', ' ', str(value).strip()).lower()
    s = re.sub(r',?\s+california$', '', s)
    s = re.sub(r'\s+city$', '', s)
    return CITY_ALIASES.get(s, s.title())

def read_table(path):
    if path.exists():
        return pd.read_csv(path, encoding='utf-8-sig')
    xlsx = path.with_suffix('.xlsx')
    if xlsx.exists():
        return pd.read_excel(xlsx)
    raise FileNotFoundError(f'Missing {path.name} (or {xlsx.name})')

def standardize(df, name, numeric_cols):
    df.columns = df.columns.astype(str).str.strip().str.lower()
    required = {'city', 'year', *numeric_cols}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f'{name}: missing columns {sorted(missing)}; got {list(df.columns)}')
    df = df[['city', 'year', *numeric_cols]].copy()
    df['city'] = df['city'].map(city_name)
    df['year'] = pd.to_numeric(df['year'], errors='coerce')
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col].astype(str).str.replace(',', '', regex=False), errors='coerce')
    df = df.dropna(subset=['city', 'year'])
    df['year'] = df['year'].astype(int)
    if df.duplicated(['city','year']).any():
        examples = df.loc[df.duplicated(['city','year'], keep=False), ['city','year']].head().to_dict('records')
        raise ValueError(f'{name}: duplicate city-year rows, likely multiple universities or geographies: {examples}. Aggregate deliberately before cleaning.')
    return df

def rent_table(df):
    df.columns = df.columns.astype(str).str.strip()
    normalized = {c.lower():c for c in df.columns}
    if {'city','year','rent'} <= set(normalized):
        return standardize(df, 'rent', ['rent'])
    # Zillow Research wide export: filter to California city observations and mean monthly values by calendar year.
    if 'RegionName' not in df.columns or 'RegionType' not in df.columns or 'State' not in df.columns:
        raise ValueError('rent file must have city,year,rent or Zillow RegionName,RegionType,State and YYYY-MM-DD month columns')
    mask = (df['State'].astype(str).str.upper().eq('CA')
            & df['RegionType'].astype(str).str.lower().eq('city'))
    dates = [c for c in df.columns if re.fullmatch(r'\d{4}-\d{2}-\d{2}', c)]
    if not dates:
        raise ValueError('Zillow export has no YYYY-MM-DD monthly columns')
    wide = df.loc[mask, ['RegionName', *dates]].copy()
    if wide.empty:
        raise ValueError('No California City-level rows found in Zillow file: check geographic granularity.')
    long = wide.melt(id_vars='RegionName', var_name='date', value_name='rent')
    long['year'] = pd.to_datetime(long['date']).dt.year
    long['city'] = long['RegionName'].map(city_name)
    long['rent'] = pd.to_numeric(long['rent'], errors='coerce')
    # Do not treat an incomplete year as a complete annual rent average.
    annual = long.dropna(subset=['rent']).groupby(['city','year']).agg(
        rent=('rent','mean'), monthly_observations=('rent','size')).reset_index()
    annual = annual.loc[annual['monthly_observations'] == 12, ['city','year','rent']]
    return standardize(annual, 'rent', ['rent'])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=Path, default=Path('raw'))
    parser.add_argument('--output', type=Path, default=Path('college_town_rent_clean.csv'))
    args = parser.parse_args()
    enrollment = standardize(read_table(args.input/'enrollment.csv'), 'enrollment', ['enrollment','on_campus_students'])
    housing = standardize(read_table(args.input/'housing.csv'), 'housing', ['renter_occupied_units'])
    rent = rent_table(read_table(args.input/'rent.csv'))
    for table, fields in [(enrollment,['enrollment','on_campus_students']), (housing,['renter_occupied_units']), (rent,['rent'])]:
        table.dropna(subset=fields, inplace=True)
    df = enrollment.merge(housing, on=['city','year'], how='inner', validate='one_to_one')
    df = df.merge(rent, on=['city','year'], how='inner', validate='one_to_one')
    df = df[(df['enrollment'] >= 0) & (df['on_campus_students'] >= 0)
            & (df['on_campus_students'] <= df['enrollment'])
            & (df['renter_occupied_units'] > 0) & (df['rent'] > 0)].copy()
    df['estimated_off_campus_students'] = df['enrollment'] - df['on_campus_students']
    df['student_demand_ratio'] = df['estimated_off_campus_students'] / df['renter_occupied_units']
    # Ratio has units of persons per occupied rental housing unit; it is not a percentage of student-rented units.
    df = df.sort_values(['city','year']).reset_index(drop=True)
    df.to_csv(args.output, index=False)
    print(f'Saved {len(df)} matching city-year rows to {args.output}')
    print(f'{df.city.nunique()} towns; years {sorted(df.year.unique().tolist())}')
    print('Rows unmatched across 3 tables are omitted (inner join). Review coverage before modeling.')
    if len(df) < 25:
        print('WARNING: Small dataset. Add more cities/years or reconsider the project before trusting the model.')
    print(df.head(8).to_string(index=False))

if __name__ == '__main__':
    main()
