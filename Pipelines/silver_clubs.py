"""Clean the club file and save clubs.csv."""

import pandas as pd

from Helpers.config import (BRONZE_DIR, CLUBS_FILE, COUNTRY_FIXES,
                            PROVINCE_FIXES, SILVER_DIR)
from Helpers.utils import fix_region, log


class ClubsCleaner:
    """Reads the clubs Excel file, cleans it, and saves clubs.csv."""

    def __init__(self):
        # Where to read from and where to save the result
        self.input_path = BRONZE_DIR / CLUBS_FILE
        self.output_path = SILVER_DIR / "clubs.csv"
        # I will keep the dataframe in self.df while I work on it
        self.df = None

    def read(self):
        """Load the Excel file into a dataframe."""
        log(f"[silver.clubs] reading {CLUBS_FILE}")
        self.df = pd.read_excel(self.input_path)
        log(f"[silver.clubs] loaded {len(self.df)} rows")
        return self

    def rename_columns(self):
        """Pick only the columns I need and give them shorter names."""
        self.df = self.df[[
            "Group number", "Name", "Primary language",
            "Address (Street and Number)", "Zipcode",
            "City", "Province", "Country",
        ]].copy()
        self.df = self.df.rename(columns={
            "Group number": "group_number",
            "Name": "club_name",
            "Primary language": "language",
            "Address (Street and Number)": "address",
            "Zipcode": "zipcode",
            "City": "city",
            "Province": "province",
            "Country": "country",
        })
        return self

    def fix_country(self):
        """Map all the Belgium spelling variants to one clean name."""
        self.df["country"] = (self.df["country"]
                              .map(COUNTRY_FIXES)
                              .fillna("Belgium"))
        return self

    def fix_province(self):
        """Strip spaces and fix province typos."""
        # First remove extra spaces (some rows have trailing spaces)
        self.df["province"] = self.df["province"].astype("string").str.strip()
        # Then map the known typos to the clean version
        self.df["province"] = (self.df["province"]
                               .map(PROVINCE_FIXES)
                               .fillna(self.df["province"]))
        return self

    def fix_city(self):
        """City in all caps becomes Title Case."""
        self.df["city"] = self.df["city"].astype("string").str.title()
        return self

    def add_region(self):
        """Add a region column (Flanders / Wallonia / Brussels)."""
        self.df["region"] = self.df["province"].apply(fix_region)
        return self

    def drop_bad_rows(self):
        """Remove rows with no group number (not real clubs)."""
        rows_before = len(self.df)
        self.df = self.df.dropna(subset=["group_number"]).reset_index(drop=True)
        dropped = rows_before - len(self.df)
        if dropped > 0:
            log(f"[silver.clubs] dropped {dropped} rows without group_number")
        # Make sure group_number is a clean integer
        self.df["group_number"] = self.df["group_number"].astype(int)
        return self

    def save(self):
        """Write the cleaned data to clubs.csv."""
        SILVER_DIR.mkdir(parents=True, exist_ok=True)
        self.df.to_csv(self.output_path, index=False, encoding="utf-8")
        log(f"[silver.clubs] wrote {self.output_path.name} "
            f"({len(self.df)} rows)")
        return self

    def run(self):
        """Run all the steps in order and return the cleaned dataframe."""
        (self.read()
             .rename_columns()
             .fix_country()
             .fix_province()
             .fix_city()
             .add_region()
             .drop_bad_rows()
             .save())
        return self.df


def clean():
    """Wrapper so main.py can still call silver_clubs.clean()."""
    return ClubsCleaner().run()


if __name__ == "__main__":
    clean()
