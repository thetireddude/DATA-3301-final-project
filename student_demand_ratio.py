import pandas as pd
import zipfile
import io
from pathlib import Path

# file locations and years to include
# run this script from your Project folder (the folder containing datasets/)
data_folder = Path("datasets")
years = range(2021, 2025)  # 2021, 2022, 2023, 2024

# IPEDS university identifiers for our ten college towns
college_ids = [110422, 110644, 110538, 110714, 110635,
               110653, 110680, 445188, 110617, 110583]


# IPEDS downloads vary in character encoding between years.
# Try UTF-8 first; use older Windows encodings as fallbacks.
def read_ipeds_csv(file):
    raw = file.read()
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            data = pd.read_csv(io.BytesIO(raw), encoding=encoding, low_memory=False)
            data.columns = (
                data.columns.astype(str)
                .str.replace("ï»¿", "", regex=False)
                .str.replace("\ufeff", "", regex=False)
                .str.strip()
            )
            return data
        except UnicodeDecodeError:
            continue
    raise ValueError("Could not decode IPEDS file")


# load and clean university enrollment data for each year
all_colleges = []

for year in years:
    print(f"Processing IPEDS {year}...")
    folder = data_folder / str(year)

    # university directory: names, locations, and UNITID
    with zipfile.ZipFile(folder / f"HD{year}.zip") as z:
        universities = read_ipeds_csv(z.open(f"hd{year}.csv"))

    # enrollment: includes different enrollment levels and categories
    with zipfile.ZipFile(folder / f"EF{year}A.zip") as z:
        enrollment = read_ipeds_csv(z.open(f"ef{year}a.csv"))

    # keep only our universities and their identifying information
    universities = universities[
        universities["UNITID"].isin(college_ids)
    ][["UNITID", "INSTNM", "CITY"]].copy()

    # EFALEVEL = 2 identifies total undergraduate enrollment
    enrollment = enrollment[
        (enrollment["UNITID"].isin(college_ids)) &
        (enrollment["EFALEVEL"] == 2)
    ][["UNITID", "EFTOTLT"]].copy()

    enrollment = enrollment.rename(
        columns={"EFTOTLT": "undergraduate_enrollment"}
    )
    enrollment["undergraduate_enrollment"] = pd.to_numeric(
        enrollment["undergraduate_enrollment"],
        errors="raise"
    )

    # combine university information with undergraduate enrollment
    college_year = universities.merge(
        enrollment,
        on="UNITID",
        how="inner",
        validate="one_to_one"
    )
    college_year = college_year.rename(
        columns={"INSTNM": "university", "CITY": "city"}
    )
    college_year["city"] = college_year["city"].str.strip()
    # UCSD is in La Jolla, a neighborhood of San Diego.
    college_year.loc[college_year["UNITID"] == 110680, "city"] = "San Diego"
    college_year["year"] = year

    # check that we found all ten universities in this year's files
    assert len(college_year) == len(college_ids), (
        f"Expected {len(college_ids)} universities for {year}; "
        f"found {len(college_year)}."
    )
    all_colleges.append(college_year)

# stack enrollment data from all years into one table
college_data = pd.concat(all_colleges, ignore_index=True)
print("\nCombined IPEDS data:")
print(college_data.head(10))


# load the manually verified off-campus/commuting percentages from CDS Section F1
housing = pd.read_csv(data_folder / "housing_percentages.csv")
housing["year"] = housing["year"].astype(int)
housing["off_campus_pct"] = pd.to_numeric(
    housing["off_campus_pct"], errors="raise"
)

# ensure that each university has at most one housing percentage per year
assert not housing.duplicated(["UNITID", "year"]).any(), (
    "Duplicate university-year rows found in housing_percentages.csv."
)
assert housing["off_campus_pct"].between(0, 100).all(), (
    "Housing percentages must be between 0 and 100."
)

# match housing percentages using BOTH university ID and year
# a left merge preserves missing data (UC Davis 2021 and 2022; Sacramento 2022)
college_data = college_data.merge(
    housing,
    on=["UNITID", "year"],
    how="left",
    validate="one_to_one"
)
print("\nEnrollment and CDS housing percentages:")
print(college_data[[
    "city", "year", "undergraduate_enrollment", "off_campus_pct"
]])


# load and clean historical Census B25003 rental housing counts
# we pair each enrollment year with the PREVIOUS ACS release year:
# 2021 -> 2020, 2022 -> 2021, 2023 -> 2022, 2024 -> 2023
all_rentals = []

for year in years:
    census_year = year - 1
    folder = data_folder / str(census_year)

    # use a filename pattern because Census downloads include timestamps
    matches = list(folder.glob(f"ACSDT5Y{census_year}.B25003*.csv"))
    assert len(matches) == 1, (
        f"Expected exactly one Census B25003 CSV for {census_year} "
        f"in {folder}; found {len(matches)}."
    )
    census_file = matches[0]
    print(f"Processing Census {census_year}: {census_file.name}")

    census = pd.read_csv(census_file, low_memory=False)

    # locate the row containing renter-occupied housing units
    assert "Label (Grouping)" in census.columns, (
        f"Census {census_year}: couldn't find 'Label (Grouping)' column."
    )
    renter_row = census[
        census["Label (Grouping)"].astype(str).str.strip() == "Renter occupied"
    ]
    assert len(renter_row) == 1, (
        f"Expected one 'Renter occupied' row for Census {census_year}; "
        f"found {len(renter_row)}."
    )

    # the downloaded table stores each city's estimate in a separate column
    records = []
    for column in census.columns:
        if column.endswith("!!Estimate"):
            city = (
                column.replace("!!Estimate", "")
                .replace(", California", "")
            )
            value = renter_row[column].iloc[0]
            records.append({
                "city": city,
                "renter_occupied_units": value
            })

    assert records, f"No city estimate columns found for Census {census_year}."
    rentals_year = pd.DataFrame(records)

    # remove the Census ' city' suffix to match IPEDS names
    rentals_year["city"] = (
        rentals_year["city"]
        .str.replace(r" city$", "", regex=True)
        .str.strip()
    )

    # convert counts such as '12,345' to numeric values
    rentals_year["renter_occupied_units"] = pd.to_numeric(
        rentals_year["renter_occupied_units"]
        .astype(str)
        .str.replace(",", "", regex=False),
        errors="coerce"
    )

    # keep only the ten towns and label both years clearly
    rentals_year = rentals_year[
        rentals_year["city"].isin(college_data["city"])
    ].copy()
    rentals_year["year"] = year
    rentals_year["census_year"] = census_year
    all_rentals.append(rentals_year)

# stack all Census years into one table
rentals = pd.concat(all_rentals, ignore_index=True)
print("\nCombined rental housing data:")
print(rentals[["city", "year", "census_year", "renter_occupied_units"]])

# check for duplicates before merging
assert not rentals.duplicated(["city", "year"]).any(), (
    "Duplicate city-year rows found in Census data."
)


# merge Census housing counts with university enrollment and CDS percentages
college_data = college_data.merge(
    rentals,
    on=["city", "year"],
    how="left",
    validate="one_to_one",
    indicator=True
)

print("\nCheck Census matches:")
print(college_data[[
    "city", "year", "census_year", "renter_occupied_units", "_merge"
]])
assert (college_data["_merge"] == "both").all(), (
    "Some college town-year records did not match the Census data."
)
college_data = college_data.drop(columns="_merge")


# check missing values before preparing the final dataset
required_columns = [
    "undergraduate_enrollment",
    "off_campus_pct",
    "renter_occupied_units"
]
print("\nMissing values by column:")
print(college_data[required_columns].isna().sum())
print("Rows before dropping missing values:", len(college_data))

# missing CDS percentages are excluded; we do NOT guess or fill them with zero
print("Excluded rows:")
print(college_data.loc[college_data[required_columns].isna().any(axis=1), ["city", "year"]])
assert college_data["renter_occupied_units"].notna().all(), "Missing Census estimates"
college_data = college_data.dropna(subset=required_columns).copy()
assert (college_data["renter_occupied_units"] > 0).all(), (
    "Renter-occupied unit counts must be positive."
)
print("Rows after dropping missing values:", len(college_data))

# export cleaned historical dataset for use in Google Colab
# student-demand ratios will be calculated in Colab, NOT in this script
college_data = college_data.sort_values(["city", "year"])
output_file = "college_town_cleaned_historical.csv"
college_data.to_csv(output_file, index=False)

print(f"\nSaved: {output_file}")
print(college_data)
