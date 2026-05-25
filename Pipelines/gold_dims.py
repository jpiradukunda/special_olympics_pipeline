"""Build the 6 dimension tables from the silver data."""

import pandas as pd

from Helpers.config import GOLD_DIR, RESULT_YEARS, SILVER_DIR, TEAM_SPORTS
from Helpers.utils import log


# Years where no Games happened because of the pandemic.
# I keep them in dim_date so the dashboard can show the gap.
PANDEMIC_GAP_YEARS = [2020, 2021]


def ordinal_suffix(number):
    """Return 'st', 'nd', 'rd', or 'th' for a number."""
    # 11, 12, 13 are special cases
    if 11 <= number <= 13:
        return "th"
    last_digit = number % 10
    if last_digit == 1:
        return "st"
    if last_digit == 2:
        return "nd"
    if last_digit == 3:
        return "rd"
    return "th"


class DimensionBuilder:
    """Builds all 6 dimension tables from the cleaned silver data."""

    def __init__(self, clubs_df, certs_df, results_df):
        self.clubs_df = clubs_df
        self.certs_df = certs_df
        self.results_df = results_df
        # Each dimension will go here once it is built
        self.dim_club = None
        self.dim_person = None
        self.dim_sport = None
        self.dim_event = None
        self.dim_place = None
        self.dim_date = None

    def build_dim_club(self):
        """Build the club dimension."""
        # Start with the master clubs file
        df = self.clubs_df[[
            "group_number", "club_name", "language", "city",
            "province", "country", "region", "address", "zipcode",
        ]].copy()

        # Some clubs appear only in results or certs (not in master file).
        # We need to add them so the foreign keys can still join.
        master_names = set(df["club_name"].dropna())
        result_names = set(self.results_df["club_name"].dropna())
        cert_names = set(self.certs_df["club_name"].dropna())
        missing = sorted((result_names | cert_names) - master_names)

        if missing:
            log(f"[gold.dims] adding {len(missing)} clubs not in master file")
            extra = pd.DataFrame({"club_name": missing})
            extra["country"] = "Belgium"
            extra["region"] = "Unknown"
            df = pd.concat([df, extra], ignore_index=True)

        # Make sure "General" exists (people without a real club)
        if "General" not in df["club_name"].values:
            general_row = pd.DataFrame([{
                "club_name": "General",
                "country": "Belgium",
                "region": "Unknown",
            }])
            df = pd.concat([df, general_row], ignore_index=True)

        # Drop duplicates and give each club a surrogate key
        df = df.drop_duplicates(subset=["club_name"]).reset_index(drop=True)
        df.insert(0, "club_sk", df.index + 1)

        self.dim_club = df
        log(f"[gold.dims] dim_club: {len(df)} rows")
        return self

    def build_dim_person(self):
        """Build the person dimension (one row per code)."""
        # Start with the certs file (it has the most info per person)
        df = self.certs_df[["code", "person_type", "gender", "dob"]].copy()
        df = df.drop_duplicates(subset=["code"])

        # Add people who only appear in the results file
        results_people = (self.results_df[["code", "role", "gender", "dob"]]
                          .drop_duplicates(subset=["code"])
                          .rename(columns={"role": "person_type"}))
        new_people = results_people[~results_people["code"].isin(df["code"])]

        if len(new_people) > 0:
            log(f"[gold.dims] adding {len(new_people)} people only in results")
            df = pd.concat([df, new_people], ignore_index=True)

        df = df.drop_duplicates(subset=["code"]).reset_index(drop=True)

        # Add birth year (helpful for age-group charts)
        df["birth_year"] = pd.to_datetime(df["dob"], errors="coerce").dt.year

        # The code is already unique so I use it as the surrogate key
        df.insert(0, "person_sk", df["code"])

        self.dim_person = df
        log(f"[gold.dims] dim_person: {len(df)} rows")
        return self

    def build_dim_sport(self):
        """Build the sport dimension (one row per sport)."""
        sport_names = sorted(self.results_df["sport"].dropna().unique())
        df = pd.DataFrame({"sport_name": sport_names})

        # Mark each sport as Team or Individual
        def get_category(name):
            if name in TEAM_SPORTS:
                return "Team"
            return "Individual"

        df["sport_category"] = df["sport_name"].apply(get_category)
        df["is_team_sport"] = (df["sport_category"] == "Team").astype(int)
        df.insert(0, "sport_sk", df.index + 1)

        self.dim_sport = df
        log(f"[gold.dims] dim_sport: {len(df)} rows")
        return self

    def build_dim_event(self):
        """Build the event dimension (one row per unique event)."""
        df = (self.results_df[["sport", "event_code", "event"]]
              .drop_duplicates()
              .reset_index(drop=True))
        df = df.rename(columns={
            "sport": "sport_name",
            "event": "event_name",
        })
        df.insert(0, "event_sk", df.index + 1)

        self.dim_event = df
        log(f"[gold.dims] dim_event: {len(df)} rows")
        return self

    def build_dim_place(self):
        """Build the place dimension from a hard-coded list of codes.

        I build it from a list (not the data) so every code is in the
        dim even if it does not appear in some years.
        """
        rows = []

        # Rankings 1st to 10th
        for pos in range(1, 11):
            suffix = ordinal_suffix(pos)
            rows.append({
                "place_code": f"{pos}{suffix}",
                "place_label": f"{pos}{suffix} place",
                "rank_order": pos,
                "is_medal": 1 if pos <= 3 else 0,
                "is_dq": 0,
                "is_dnx": 0,
            })

        # Disqualification codes.
        # "DQ: HE" is normalised to "DQ-HE" in silver, so I do not
        # need a separate row for it here.
        dq_codes = {
            "DQ": "Disqualified",
            "DQ-FAL": "Disqualified - false start",
            "DQ-FOU": "Disqualified - foul",
            "DQ-GATE": "Disqualified - gate",
            "DQ-HE": "Disqualified - heel",
            "DQ-INT": "Disqualified - interference",
            "DQ-LI": "Disqualified - line",
            "DQ-ME": "Disqualified - method",
            "DQ-SUIT": "Disqualified - suit",
            "DQ-TEC": "Disqualified - technical",
            "DQ-USC": "Disqualified - unsportsmanlike conduct",
        }
        for code, label in dq_codes.items():
            rows.append({
                "place_code": code, "place_label": label,
                "rank_order": 90,
                "is_medal": 0, "is_dq": 1, "is_dnx": 0,
            })

        # Did not start / finish / compete / time
        dnx_codes = {
            "DNS": "Did not start",
            "DNF": "Did not finish",
            "DNC": "Did not compete",
            "DNT": "Did not time",
        }
        for code, label in dnx_codes.items():
            rows.append({
                "place_code": code, "place_label": label,
                "rank_order": 95,
                "is_medal": 0, "is_dq": 0, "is_dnx": 1,
            })

        # One catch-all row for everything else (aquatics levels, etc.)
        rows.append({
            "place_code": "OTHER",
            "place_label": "Other (skill level / participation)",
            "rank_order": 99,
            "is_medal": 0, "is_dq": 0, "is_dnx": 0,
        })

        df = pd.DataFrame(rows)
        df.insert(0, "place_sk", df.index + 1)

        self.dim_place = df
        log(f"[gold.dims] dim_place: {len(df)} rows")
        return self

    def build_dim_date(self):
        """Build the date dimension (one row per year)."""
        # Include the pandemic gap years so the dashboard can show them
        all_years = sorted(set(RESULT_YEARS + PANDEMIC_GAP_YEARS))
        rows = []
        for year in all_years:
            rows.append({
                "year": year,
                "year_label": f"Games {year}",
                "is_pandemic_gap": 1 if year in PANDEMIC_GAP_YEARS else 0,
            })
        df = pd.DataFrame(rows)
        df.insert(0, "date_sk", df.index + 1)

        self.dim_date = df
        log(f"[gold.dims] dim_date: {len(df)} rows")
        return self

    def save_one(self, df, name):
        """Save one dimension to the Gold folder."""
        GOLD_DIR.mkdir(parents=True, exist_ok=True)
        output_path = GOLD_DIR / f"{name}.csv"
        df.to_csv(output_path, index=False, encoding="utf-8")
        log(f"[gold.dims] saved {name}.csv")

    def save_all(self):
        """Save all 6 dimensions to the Gold folder."""
        self.save_one(self.dim_club, "dim_club")
        self.save_one(self.dim_person, "dim_person")
        self.save_one(self.dim_sport, "dim_sport")
        self.save_one(self.dim_event, "dim_event")
        self.save_one(self.dim_place, "dim_place")
        self.save_one(self.dim_date, "dim_date")
        return self

    def run(self):
        """Build all 6 dimensions and return them as a dict."""
        (self.build_dim_club()
             .build_dim_person()
             .build_dim_sport()
             .build_dim_event()
             .build_dim_place()
             .build_dim_date()
             .save_all())
        return {
            "dim_club": self.dim_club,
            "dim_person": self.dim_person,
            "dim_sport": self.dim_sport,
            "dim_event": self.dim_event,
            "dim_place": self.dim_place,
            "dim_date": self.dim_date,
        }


def build_all(clubs_df, certs_df, results_df):
    """Wrapper for main.py."""
    return DimensionBuilder(clubs_df, certs_df, results_df).run()


if __name__ == "__main__":
    # Allow running this file on its own (read silver from disk)
    clubs = pd.read_csv(SILVER_DIR / "clubs.csv")
    certs = pd.read_csv(SILVER_DIR / "certifications.csv")
    results = pd.read_csv(SILVER_DIR / "results.csv")
    build_all(clubs, certs, results)
