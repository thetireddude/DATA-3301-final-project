DATA 3301: College town off-campus student demand and rent

Files:
clean_local.py : run on your computer, not in Colab
college_town_rent_colab.ipynb : upload to and open in Google Colab

1. Download and curate source data into a folder called raw:
   enrollment.csv: city,year,enrollment,on_campus_students
   housing.csv: city,year,renter_occupied_units
   rent.csv: city,year,rent
      ALTERNATIVELY rent.csv can be a Zillow ZORI city-level wide CSV
      containing RegionName, RegionType, State and monthly YYYY-MM-DD columns.

IMPORTANT:
- Use FALL enrollment rather than 12-month unduplicated enrollment to match
  a point-in-time measure. If institutions have more than one campus in a city,
  aggregate to a city-year deliberately.
- on_campus_students must be actual on-campus residents, not just housing beds.
  If such data are missing, don't silently substitute capacity; either document
  a capacity-based proxy or choose a different directly measured X.
- Census ACS B25003_003E is occupied renter housing units, NOT vacancies or
  units advertised for rent.
- All three inputs must use consistent geography and years. Beware Zillow's
  missing city series and partially observed years. Yearly ZORI is average
  monthly typical *market rent*, not average paid contract rent.

2. Install dependencies: python -m pip install pandas numpy openpyxl
3. Run:
     python clean_local.py --input raw --output college_town_rent_clean.csv
4. Review printed town/year coverage; open the resulting CSV to inspect it.
5. Open college_town_rent_colab.ipynb in Colab and upload the clean CSV.

Suggested sources:
IPEDS Data Files: https://nces.ed.gov/ipeds/datacenter/DataFiles.aspx
ACS Table B25003: https://data.census.gov/table/ACSDT5Y2024.B25003
Zillow Research: https://www.zillow.com/research/data/

Analysis question:
Will the ratio of estimated off-campus students to renter-occupied housing units
predict next-year typical market rent in California public-university towns,
after accounting for current rent?

Hypothesis: Higher ratio predicts higher next-year rents (all else equal).
This is observational prediction, not a causal claim.
