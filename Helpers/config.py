"""
Paths and lookup tables for the whole project.

I keep all the paths and "fix this messy data" maps in one file.
This way the cleaning scripts stay short and easy to read.
"""

from pathlib import Path


# ---- Folders ------------------------------------------------------

# This file lives inside Helpers/, so going up two folders gives us
# the project root.
PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "Data"
BRONZE_DIR = DATA_DIR / "Bronze"
SILVER_DIR = DATA_DIR / "Silver"
GOLD_DIR = DATA_DIR / "Gold"


# ---- Source file names --------------------------------------------

# These are the raw Excel files we got from the ERP export.
CLUBS_FILE = "Thomas More Data Clubs.xlsx"
CERTS_FILE = "Thomas More Data Certifications.xlsx"

# One results file per year. There is no 2020 or 2021 file because
# the Games did not happen during the pandemic.
RESULT_YEARS = [2015, 2016, 2017, 2018, 2019, 2022, 2023, 2024, 2025]


# ---- Country fixes ------------------------------------------------

# In the source file, the country "Belgium" is written in many ways.
# We map every version to the same clean name.
COUNTRY_FIXES = {
    "BELGIQUE": "Belgium", "Belgique": "Belgium", "belgique": "Belgium",
    "BELGIË": "Belgium", "België": "Belgium", "Belgïe": "Belgium",
    "BELGIE": "Belgium", "Belgie": "Belgium",
    "Belgium": "Belgium", "Belguim": "Belgium", "Belgïum": "Belgium",
    # In some rows a city or region was put in the country field by mistake.
    "WAREGEM": "Belgium",
    "West-Vlaanderen": "Belgium",
    "Luxembourg": "Belgium",
}


# ---- Province name fixes ------------------------------------------

# After my data audit I found 13 clubs with province typos that made
# them show up as "Unknown" region on the map. Adding all the variants
# here so the region lookup works correctly.
#
# Note: trailing/leading spaces are removed in silver_clubs.py with
# .str.strip() so I do not need to list space-only variants here.
PROVINCE_FIXES = {
    # All-caps versions
    "ANTWERPEN": "Antwerpen",
    "HAINAUT": "Hainaut",
    "BRUSSEL": "Brussel/Bruxelles",
    "Bruxelles": "Brussel/Bruxelles",
    # Dash vs space variants
    "Vlaams-Brabant": "Vlaams Brabant",
    "Oost Vlaanderen": "Oost-Vlaanderen",
    "West- Vlaanderen": "West-Vlaanderen",
    # Typos found in the data
    "Babant Wallon": "Brabant Wallon",
    "Brabant-Wallon": "Brabant Wallon",
}


# ---- Sport name fix -----------------------------------------------

# "Swimming" and "Aquatics/Swimming" are the same sport.
SPORT_FIXES = {
    "Swimming": "Aquatics/Swimming",
}


# ---- Team sports list ---------------------------------------------

# Used to mark sports as team or individual in dim_sport.
TEAM_SPORTS = {
    "Basketball", "Floorball", "Football/Soccer",
    "Netball", "Sportgames",
}


# ---- Place column groups ------------------------------------------

# These sets help us flag each result row as medal, ranked, DQ, or DNX.
MEDAL_PLACES = {"1st", "2nd", "3rd"}

RANK_PLACES = {"1st", "2nd", "3rd", "4th", "5th",
               "6th", "7th", "8th", "9th", "10th"}

# All the different ways the source marks a disqualification.
# Note: "DQ: HE" is normalized to "DQ-HE" in silver_results.py
# because they mean the same thing (just a typo with a colon
# instead of a dash), so it is not in this list anymore.
DQ_PLACES = {
    "DQ", "DQ-FAL", "DQ-FOU", "DQ-GATE", "DQ-HE", "DQ-INT",
    "DQ-LI", "DQ-ME", "DQ-SUIT", "DQ-TEC", "DQ-USC",
}

# Did not start / finish / compete / time.
DNX_PLACES = {"DNS", "DNF", "DNC", "DNT"}
