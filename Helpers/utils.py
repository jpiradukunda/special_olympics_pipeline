"""
Small helper functions used by more than one script.

Also includes the validation checks that run at the end of the
pipeline. They print row counts, null counts, and foreign key checks
so we can copy the output into the project documentation.
"""

import re
from datetime import datetime

import pandas as pd
from openpyxl import load_workbook

from Helpers.config import (BRONZE_DIR, CERTS_FILE, CLUBS_FILE,
                            DNX_PLACES, DQ_PLACES, RANK_PLACES,
                            RESULT_YEARS)


# ---- Simple logger ------------------------------------------------

def log(message):
    """Print a message with the current time at the start.

    A small wrapper around print() so the output is easier to read.
    """
    now = datetime.now().strftime("%H:%M:%S")
    print(f"[{now}] {message}")


# ---- Small data cleaners ------------------------------------------

def fix_gender(value):
    """Turn the gender column into Male / Female / Unknown.

    The certifications file uses M, F, U.
    The results files use Male, Female, Unknown.
    We want the same values in both, so we map everything to the long form.
    """
    if pd.isna(value):
        return "Unknown"
    gender_text = str(value).strip().upper()
    if gender_text in ("M", "MALE"):
        return "Male"
    if gender_text in ("F", "FEMALE"):
        return "Female"
    return "Unknown"


def fix_region(province):
    """Map a Belgian province to its region.

    We use this for the map visual in Power BI.
    """
    if pd.isna(province):
        return "Unknown"

    flanders = {"Antwerpen", "Limburg", "Oost-Vlaanderen",
                "Vlaams Brabant", "West-Vlaanderen"}
    wallonia = {"Hainaut", "Liège", "Luxembourg", "Namur", "Brabant Wallon"}

    if province in flanders:
        return "Flanders"
    if province in wallonia:
        return "Wallonia"
    if "Brussel" in str(province) or "Bruxelles" in str(province):
        return "Brussels"
    return "Unknown"


def age_band(age):
    """Group ages into bands so charts in Power BI stay clean."""
    if pd.isna(age):
        return "Unknown"
    if age < 15:
        return "Under 15"
    if age < 22:
        return "15 - 21"
    if age < 30:
        return "22 - 29"
    if age < 40:
        return "30 - 39"
    return "40+"


# ---- Score parser --------------------------------------------------

# The Score column has different shapes for different sports.
# Examples:
#   "18m, 28.00cm"             -> 18.28 metres      (a throw)
#   "1km, 215m, 0.00cm"        -> 1215 metres       (long distance)
#   "0 min, 8.89 sec"          -> 8.89 seconds      (a sprint)
#   "1 hr, 58 min, 20.10 sec"  -> 7100.10 seconds   (cycling, triathlon)
#   "6 points"                 -> 6.0 points        (table tennis, basketball)
#   "785"                      -> 785 points        (bowling, no unit written)
# Anything else returns (None, None).
#
# IMPORTANT: The ORDER of the patterns matters!
# The "hours" pattern must be tried BEFORE the "minutes only" pattern.
# If we do not, a value like "1 hr, 58 min, 20 sec" will partial-match
# the "58 min, 20 sec" part and the hours get silently lost.
# I found this bug during my data audit - 105 cycling times were wrong.

# Long distance with kilometres (rare but happens in long cycling)
km_distance_pattern = re.compile(
    r"(\d+)\s*km\s*,\s*(\d+(?:\.\d+)?)\s*m\s*,\s*(\d+(?:\.\d+)?)\s*cm",
    re.IGNORECASE
)

# Standard distance (most throws and jumps)
distance_pattern = re.compile(
    r"(\d+(?:\.\d+)?)\s*m\s*,\s*(\d+(?:\.\d+)?)\s*cm", re.IGNORECASE
)

# Time with hours (cycling and triathlon long races)
hours_time_pattern = re.compile(
    r"(\d+)\s*hr\s*,\s*(\d+)\s*min\s*,\s*(\d+(?:\.\d+)?)\s*sec",
    re.IGNORECASE
)

# Time without hours (most running and swimming events)
time_pattern = re.compile(
    r"(\d+)\s*min\s*,\s*(\d+(?:\.\d+)?)\s*sec", re.IGNORECASE
)

# Score in points
points_pattern = re.compile(r"(\d+(?:\.\d+)?)\s*points?", re.IGNORECASE)

# A plain number with no unit, like bowling "785"
bare_number_pattern = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*$")


def parse_score(raw):
    """Try to turn the raw Score string into a number and a unit.

    Returns a tuple: (value, unit).
    Unit is one of: 'metres', 'seconds', 'points', or None.
    """
    if pd.isna(raw):
        return (None, None)

    text = str(raw).strip()

    # Try long distance with km first (more specific than plain metres).
    match = km_distance_pattern.search(text)
    if match:
        metres = (int(match.group(1)) * 1000
                  + float(match.group(2))
                  + float(match.group(3)) / 100.0)
        return (round(metres, 4), "metres")

    # Then plain distance (throws and jumps).
    match = distance_pattern.search(text)
    if match:
        metres = float(match.group(1)) + float(match.group(2)) / 100.0
        return (round(metres, 4), "metres")

    # Try time WITH hours BEFORE the simpler minute/second time.
    # Otherwise the hours get dropped silently (see the comment above).
    match = hours_time_pattern.search(text)
    if match:
        total_seconds = (int(match.group(1)) * 3600
                         + int(match.group(2)) * 60
                         + float(match.group(3)))
        return (round(total_seconds, 3), "seconds")

    # Then time without hours (running and swimming).
    match = time_pattern.search(text)
    if match:
        total_seconds = int(match.group(1)) * 60 + float(match.group(2))
        return (round(total_seconds, 3), "seconds")

    # Then points (most team sports).
    match = points_pattern.search(text)
    if match:
        return (round(float(match.group(1)), 2), "points")

    # Last try: a plain number with no unit, like bowling scores "785".
    match = bare_number_pattern.search(text)
    if match:
        return (round(float(match.group(1)), 2), "points")

    return (None, None)


# ---- Place categoriser --------------------------------------------

def categorise_place(value):
    """Put a Place value into one of 5 simple buckets.

    This makes filters in Power BI much easier than working with
    20+ different raw codes.
    """
    if pd.isna(value):
        return "Missing"

    text = str(value).strip()
    if text in RANK_PLACES:
        return "Ranked"
    if text in DQ_PLACES:
        return "Disqualified"
    if text in DNX_PLACES:
        return "Did not finish"
    # Aquatics skill levels look like "AQ 0.1" or "SW3.2".
    if text.startswith("AQ ") or text.startswith("SW"):
        return "Aquatics level"
    return "Other"


# ---- Validation helpers -------------------------------------------
# These run at the end of the pipeline to prove the data is clean.

def count_rows_in_excel(path):
    """Count the data rows in one raw Excel file.

    We use openpyxl because it is faster than pandas when we only need
    the row count and not the actual values.
    """
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
        sheet = workbook.active
        # max_row includes the header line, so we subtract 1.
        rows = max(sheet.max_row - 1, 0)
        workbook.close()
        return rows
    except FileNotFoundError:
        log(f"[validation] WARNING: raw file not found: {path.name}")
        return 0


def print_null_counts(data, table_name, columns):
    """Print how many empty values each important column has."""
    log(f"[validation.nulls] {table_name}")
    for column in columns:
        if column in data.columns:
            missing_count = int(data[column].isna().sum())
            log(f"    {column}: {missing_count} missing")


def print_duplicate_count(data, table_name, columns):
    """Print how many duplicate rows exist for a set of key columns."""
    columns_in_data = [c for c in columns if c in data.columns]
    if not columns_in_data:
        return
    duplicate_count = int(data.duplicated(subset=columns_in_data).sum())
    key_label = " + ".join(columns_in_data)
    log(f"[validation.duplicates] {table_name} by {key_label}: "
        f"{duplicate_count}")


def check_foreign_key(fact_data, fact_name, fk_column,
                     dim_data, dim_name, dim_key_column):
    """Check that a fact table's FK values all exist in the matching dim.

    Prints two numbers:
      - how many fact rows have an empty FK (null)
      - how many FK values do not exist in the dimension (orphans)
    Both numbers should be 0 in a good star schema.
    """
    if fk_column not in fact_data.columns:
        return
    if dim_key_column not in dim_data.columns:
        return

    null_count = int(fact_data[fk_column].isna().sum())
    fact_values = set(fact_data[fk_column].dropna())
    dim_values = set(dim_data[dim_key_column].dropna())
    orphan_count = len(fact_values - dim_values)

    log(f"[validation.fk] {fact_name}.{fk_column} -> "
        f"{dim_name}.{dim_key_column}: "
        f"{null_count} null, {orphan_count} orphans")


# ---- Main validation function -------------------------------------

def validate_pipeline(clubs, certs, results, dims,
                      fact_results, fact_certs):
    """Run all the checks at the end of the pipeline.

    The goal is to prove four things:
      1. Row counts are under control (raw vs silver vs gold)
      2. Important columns are not unexpectedly empty
      3. Business keys (codes, names) have no duplicates
      4. Every fact row links to a real dimension row
    """
    log("===== Validation =====")

    # 1. Row counts: raw Excel vs cleaned silver
    raw_clubs = count_rows_in_excel(BRONZE_DIR / CLUBS_FILE)
    raw_certs = count_rows_in_excel(BRONZE_DIR / CERTS_FILE)
    raw_results = 0
    for year in RESULT_YEARS:
        raw_results += count_rows_in_excel(
            BRONZE_DIR / f"Thomas More Results {year}.xlsx"
        )

    log("[validation.rows] Raw vs Silver")
    log(f"    clubs:          raw={raw_clubs}, silver={len(clubs)}, "
        f"difference={raw_clubs - len(clubs)}")
    log(f"    certifications: raw={raw_certs}, silver={len(certs)}, "
        f"difference={raw_certs - len(certs)}")
    log(f"    results:        raw={raw_results}, silver={len(results)}, "
        f"difference={raw_results - len(results)}")

    log("[validation.rows] Silver vs Gold facts")
    log(f"    results silver rows={len(results)}, "
        f"fact_results rows={len(fact_results)}")
    log(f"    certifications silver rows={len(certs)}, "
        f"fact_certifications rows={len(fact_certs)}")

    # 2. Null checks on the most important columns
    print_null_counts(clubs, "silver.clubs",
                      ["group_number", "club_name", "city",
                       "province", "country", "region"])
    print_null_counts(certs, "silver.certifications",
                      ["code", "club_name", "person_type", "gender", "dob"])
    print_null_counts(results, "silver.results",
                      ["code", "club_name", "sport", "event",
                       "place_raw", "year"])
    print_null_counts(fact_results, "gold.fact_results",
                      ["person_sk", "club_sk", "sport_sk",
                       "event_sk", "date_sk", "place_sk"])
    print_null_counts(fact_certs, "gold.fact_certifications",
                      ["person_sk", "club_sk"])

    # 3. Duplicate checks on the natural keys
    print_duplicate_count(clubs, "silver.clubs", ["group_number"])
    print_duplicate_count(certs, "silver.certifications", ["code"])
    print_duplicate_count(dims["dim_club"], "dim_club", ["club_name"])
    print_duplicate_count(dims["dim_person"], "dim_person", ["person_sk"])
    print_duplicate_count(dims["dim_sport"], "dim_sport", ["sport_name"])
    print_duplicate_count(dims["dim_event"], "dim_event",
                          ["sport_name", "event_code", "event_name"])
    print_duplicate_count(dims["dim_date"], "dim_date", ["year"])

    # 4. Foreign key checks for both fact tables
    check_foreign_key(fact_results, "fact_results", "person_sk",
                      dims["dim_person"], "dim_person", "person_sk")
    check_foreign_key(fact_results, "fact_results", "club_sk",
                      dims["dim_club"], "dim_club", "club_sk")
    check_foreign_key(fact_results, "fact_results", "sport_sk",
                      dims["dim_sport"], "dim_sport", "sport_sk")
    check_foreign_key(fact_results, "fact_results", "event_sk",
                      dims["dim_event"], "dim_event", "event_sk")
    check_foreign_key(fact_results, "fact_results", "date_sk",
                      dims["dim_date"], "dim_date", "date_sk")
    check_foreign_key(fact_results, "fact_results", "place_sk",
                      dims["dim_place"], "dim_place", "place_sk")
    check_foreign_key(fact_certs, "fact_certifications", "person_sk",
                      dims["dim_person"], "dim_person", "person_sk")
    check_foreign_key(fact_certs, "fact_certifications", "club_sk",
                      dims["dim_club"], "dim_club", "club_sk")

    # 5. Score parsing quality
    if "score_raw" in results.columns and "score_value" in results.columns:
        has_raw_score = results["score_raw"].notna()
        not_parsed = has_raw_score & results["score_value"].isna()
        log("[validation.scores]")
        log(f"    rows with a score in the source: {int(has_raw_score.sum())}")
        log(f"    rows we could not parse:         {int(not_parsed.sum())}")
        if int(not_parsed.sum()) > 0:
            examples = (results.loc[not_parsed, "score_raw"]
                        .dropna()
                        .astype(str)
                        .drop_duplicates()
                        .head(5)
                        .tolist())
            log(f"    examples not parsed: {examples}")

    # 6. Placement coverage (added after the data audit).
    # We use this to compute the correct DQ % in Power BI.
    if "has_placement" in results.columns:
        with_placement = int(results["has_placement"].sum())
        log("[validation.placement]")
        log(f"    rows with a placement recorded: {with_placement}")
        log(f"    rows without a placement:       "
            f"{len(results) - with_placement}")

    # 7. Round type coverage (Divisioning / Final / Regular).
    # Used for the 20% rule analysis in Power BI.
    if "round_type" in results.columns:
        log("[validation.round_type]")
        for round_name, count in results["round_type"].value_counts().items():
            log(f"    {round_name}: {count}")

    log("===== Validation finished =====")
