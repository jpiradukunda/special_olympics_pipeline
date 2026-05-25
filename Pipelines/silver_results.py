"""Read the 9 yearly result files, clean them, save results.csv."""

import re

import pandas as pd

from Helpers.config import (BRONZE_DIR, DNX_PLACES, DQ_PLACES,
                            MEDAL_PLACES, RANK_PLACES, RESULT_YEARS,
                            SILVER_DIR, SPORT_FIXES)
from Helpers.utils import categorise_place, fix_gender, log, parse_score


# Pattern to pull the event code from the event text.
# Examples: "AT17 - ...", "SW3 - ...", "APA - ...", "AG - ..."
EVENT_CODE_PATTERN = re.compile(r"^([A-Z]{2,4}\d{0,3})\s*-")


def get_event_code(event_text):
    """Get the code from the start of an event name."""
    if pd.isna(event_text):
        return ""
    match = EVENT_CODE_PATTERN.match(str(event_text))
    if match:
        return match.group(1)
    return ""


def get_round_type(event_text):
    """Tell us if the event is Divisioning, Final, or Regular."""
    if pd.isna(event_text):
        return "Regular"
    text = str(event_text).lower()
    if "divisioning" in text:
        return "Divisioning"
    if "final" in text:
        return "Final"
    return "Regular"


def clean_event_name(event_text):
    """Strip spaces and remove '(copy of)' prefix from event names."""
    if pd.isna(event_text):
        return event_text
    text = str(event_text).strip()
    # Some events have a "(copy of)" prefix from when the ERP got duplicated.
    # Without this fix the same event would show up twice in dim_event.
    text = re.sub(r"^\(copy of\)\s*", "", text)
    return text


class ResultsCleaner:
    """Reads the 9 yearly result files, joins them, cleans them."""

    def __init__(self):
        self.output_path = SILVER_DIR / "results.csv"
        self.df = None

    def read_all_years(self):
        """Read each yearly file and join them into one big table."""
        yearly_tables = []
        for year in RESULT_YEARS:
            filename = f"Thomas More Results {year}.xlsx"
            one_year = pd.read_excel(BRONZE_DIR / filename)

            # The 2023 file is missing one column. Add it empty so all
            # files have the same shape before we join them.
            if "Summary (all)" not in one_year.columns:
                one_year["Summary (all)"] = pd.NA

            # Tag each row with its year
            one_year["year"] = year

            log(f"[silver.results] read {len(one_year)} rows from {filename}")
            yearly_tables.append(one_year)

        self.df = pd.concat(yearly_tables, ignore_index=True)
        log(f"[silver.results] combined: {len(self.df)} rows total")
        return self

    def drop_empty_rows(self):
        """Drop rows where both Code and Club are empty."""
        rows_before = len(self.df)
        self.df = (self.df.dropna(subset=["Code", "Club"], how="all")
                          .reset_index(drop=True))
        dropped = rows_before - len(self.df)
        if dropped > 0:
            log(f"[silver.results] dropped {dropped} empty rows")
        return self

    def rename_columns(self):
        """Use shorter snake_case column names."""
        self.df = self.df.rename(columns={
            "Code": "code",
            "Club": "club_name",
            "Sport": "sport",
            "Role": "role",
            "DOB": "dob",
            "Age": "age",
            "Gender": "gender",
            "Event": "event",
            "Place": "place_raw",
            "Score": "score_raw",
            "Summary (all)": "summary",
        })
        return self

    def clean_events(self):
        """Clean event names BEFORE using them anywhere else."""
        self.df["event"] = self.df["event"].apply(clean_event_name)
        return self

    def clean_columns(self):
        """Fix the basic column values."""
        # Swimming -> Aquatics/Swimming (same sport, different names)
        self.df["sport"] = (self.df["sport"]
                            .map(SPORT_FIXES)
                            .fillna(self.df["sport"]))
        # Gender values match the certs file
        self.df["gender"] = self.df["gender"].apply(fix_gender)
        # Bad ages become empty
        self.df["age"] = self.df["age"].where(self.df["age"].between(5, 100))
        # Pull the event code from the (cleaned) event text
        self.df["event_code"] = self.df["event"].apply(get_event_code)
        # Tag each row with its round type
        self.df["round_type"] = self.df["event"].apply(get_round_type)
        # The source uses "DQ-HE" and "DQ: HE" for the same reason.
        # Make them all "DQ-HE" so dim_place does not have two rows.
        self.df["place_raw"] = self.df["place_raw"].replace({"DQ: HE": "DQ-HE"})
        return self

    def parse_scores(self):
        """Turn the raw score text into a number and a unit."""
        parsed = self.df["score_raw"].apply(parse_score)
        self.df["score_value"] = parsed.apply(lambda x: x[0])
        self.df["score_unit"] = parsed.apply(lambda x: x[1])
        return self

    def add_place_flags(self):
        """Sort Place values into clear buckets and add flag columns."""
        self.df["place_category"] = self.df["place_raw"].apply(categorise_place)
        self.df["is_medal"] = (self.df["place_raw"]
                               .isin(MEDAL_PLACES).astype(int))
        self.df["is_ranked"] = (self.df["place_raw"]
                                .isin(RANK_PLACES).astype(int))
        self.df["is_dq"] = (self.df["place_raw"]
                            .isin(DQ_PLACES).astype(int))
        self.df["is_dnx"] = (self.df["place_raw"]
                             .isin(DNX_PLACES).astype(int))
        # has_placement = 1 if there is any placement, 0 if empty.
        # I need this for the correct DQ percentage in Power BI:
        # DQ rate = SUM(is_dq) / SUM(has_placement), NOT / total rows.
        # About 24% of rows have no placement (Sportgames, APA, etc).
        self.df["has_placement"] = self.df["place_raw"].notna().astype(int)
        return self

    def save(self):
        """Write the cleaned data to results.csv."""
        SILVER_DIR.mkdir(parents=True, exist_ok=True)
        self.df.to_csv(self.output_path, index=False, encoding="utf-8")
        log(f"[silver.results] wrote {self.output_path.name} "
            f"({len(self.df)} rows)")
        return self

    def run(self):
        """Run all the steps in order."""
        (self.read_all_years()
             .drop_empty_rows()
             .rename_columns()
             .clean_events()
             .clean_columns()
             .parse_scores()
             .add_place_flags()
             .save())
        return self.df


def clean():
    """Wrapper for main.py."""
    return ResultsCleaner().run()


if __name__ == "__main__":
    clean()
