import pandas as pd
import zipfile
from pathlib import Path

data_folder = Path("datasets")

years = range(2021, 2025)

college_ids = [110422, 110644, 110538, 110714, 110635]

# load university datasets
all_colleges = []

for year in years:
    print(f"Processing IPEDS {year}...")

    folder = data_folder / str(year)

    with zipfile.ZipFile(folder / f"HD{year}.zip") as z:
        universities = pd.read_csv(
            z.open(f"hd{year}.csv"),
            encoding="utf-8-sig",
            low_memory=False
        )

    with zipfile.ZipFile(folder / f"EF{year}A.zip") as z:
        enrollment = pd.read_csv(
            z.open(f"ef{year}a.csv"),
            low_memory=False
        )

    universities = universities[
        universities["UNITID"].isin(college_ids)
    ][["UNITID", "INSTNM", "CITY"]].copy()

    enrollment = enrollment[
        (enrollment["UNITID"].isin(college_ids)) &
        (enrollment["EFALEVEL"] == 2)
    ][["UNITID", "EFTOTLT"]].copy()

    enrollment = enrollment.rename(
        columns={"EFTOTLT": "undergraduate_enrollment"}
    )

    college_year = universities.merge(
        enrollment,
        on="UNITID",
        how="inner",
        validate="one_to_one"
    )

    college_year = college_year.rename(
        columns={
            "INSTNM": "university",
            "CITY": "city"
        }
    )

    college_year["year"] = year

    all_colleges.append(college_year)

college_data = pd.concat(
    all_colleges,
    ignore_index=True
)

print(college_data.head(10))

# figures from common datasets

housing = pd.read_csv("datasets/housing_percentages.csv")

housing["year"] = housing["year"].astype(int)

# merge housing percentages into dataset 

college_data = college_data.merge(
    housing,
    on=["UNITID", "year"],
    how="left",
    validate="one_to_one"
)

print(college_data[[
    "city",
    "year",
    "undergraduate_enrollment",
    "off_campus_pct"
]])


# load rental housing data
census = pd.read_csv(
    rental_data
)

print(f"census shape:\n {census.shape}")
print(census.iloc[:, :5])

# extract renter occupied row

renter_row = census[
    census["Label (Grouping)"].str.strip() == "Renter occupied"
]

print(renter_row.iloc[:, :5])


# extract cities and estimates
records = []

for column in census.columns:
    if column.endswith("!!Estimate"):
        city = column.replace(
            "!!Estimate", ""
        ).replace(
            ", California", ""
        )

        value = renter_row[column].iloc[0]

        records.append({
            "city": city,
            "renter_occupied_units": value
        })

rentals = pd.DataFrame(records)

print(rentals.head())

# standardizing city names

rentals["city"] = (
    rentals["city"]
    .str.replace(r" city$", "", regex=True)
    .str.strip()
)

rentals["renter_occupied_units"] = pd.to_numeric(
    rentals["renter_occupied_units"]
        .astype(str)
        .str.replace(",", "", regex=False),
    errors="coerce"
)

rentals = rentals[
    rentals["city"].isin(college_data["city"])
]

print(rentals)

# merge census and university datasets


college_data = college_data.merge(
    rentals,
    on="city",
    how="left",
    validate="many_to_one",
    indicator=True
)

print(college_data[[
    "city",
    "_merge",
    "renter_occupied_units"
]])

assert (college_data["_merge"] == "both").all(), (
    "Some college towns did not match the Census data."
)

college_data = college_data.drop(columns="_merge")


college_data.to_csv(
    f"college_town_cleaned_{year}.csv",
    index=False
)

print(college_data)





