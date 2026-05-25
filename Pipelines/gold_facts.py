"""Build the 2 fact tables from the silver data and the dimensions."""

import pandas as pd

from Helpers.config import GOLD_DIR, SILVER_DIR
from Helpers.utils import log


class FactBuilder:
    """Builds fact_results and fact_certifications from silver + dims."""

    def __init__(self, certs_df, results_df, dims):
        self.certs_df = certs_df
        self.results_df = results_df
        self.dims = dims
        # The fact tables will go here once built
        self.fact_results = None
        self.fact_certs = None

    def build_fact_results(self):
        """Join results to all dimensions and pick the surrogate keys."""
        df = self.results_df.copy()

        # Step 1: club_sk - look up by club name
        df = df.merge(
            self.dims["dim_club"][["club_sk", "club_name"]],
            on="club_name", how="left",
        )

        # Step 2: person_sk - same as the code in dim_person
        df["person_sk"] = df["code"]

        # Step 3: sport_sk - look up by sport name
        sport_lookup = (self.dims["dim_sport"][["sport_sk", "sport_name"]]
                        .rename(columns={"sport_name": "sport"}))
        df = df.merge(sport_lookup, on="sport", how="left")

        # Step 4: event_sk - look up by sport + event_code + event name
        event_lookup = (self.dims["dim_event"]
                        .rename(columns={"sport_name": "sport",
                                         "event_name": "event"}))
        df = df.merge(
            event_lookup[["event_sk", "sport", "event_code", "event"]],
            on=["sport", "event_code", "event"], how="left",
        )

        # Step 5: date_sk - look up by year
        df = df.merge(
            self.dims["dim_date"][["date_sk", "year"]],
            on="year", how="left",
        )

        # Step 6: place_sk - look up by place_raw -> place_code.
        # If we don't find a match, fall back to the "OTHER" row.
        place_lookup = self.dims["dim_place"][["place_sk", "place_code"]]
        df = df.merge(
            place_lookup,
            left_on="place_raw", right_on="place_code", how="left",
        )
        other_sk = place_lookup.loc[
            place_lookup["place_code"] == "OTHER", "place_sk"
        ].iloc[0]
        df["place_sk"] = df["place_sk"].fillna(other_sk).astype(int)

        # Step 7: pick the final columns I want in the fact table
        fact = df[[
            "person_sk", "club_sk", "sport_sk", "event_sk",
            "date_sk", "place_sk",
            "age", "score_value", "score_unit", "score_raw",
            "place_raw", "place_category", "round_type",
            "is_medal", "is_dq", "is_dnx", "is_ranked", "has_placement",
        ]].copy()
        fact = fact.rename(columns={"age": "age_at_event"})

        # Step 8: add a surrogate key for the fact row itself
        fact.insert(0, "result_sk", range(1, len(fact) + 1))

        # Step 9: warn if any foreign key is empty (should be 0)
        for fk_col in ["club_sk", "sport_sk", "event_sk", "date_sk"]:
            nulls = fact[fk_col].isna().sum()
            if nulls > 0:
                log(f"[gold.facts] WARNING: {nulls} rows have null {fk_col}")

        self.fact_results = fact
        log(f"[gold.facts] fact_results: {len(fact)} rows")
        return self

    def build_fact_certifications(self):
        """One row per person with their certificate flags."""
        df = self.certs_df.copy()

        # Look up the club surrogate key
        df = df.merge(
            self.dims["dim_club"][["club_sk", "club_name"]],
            on="club_name", how="left",
        )

        # person_sk is the same as the code
        df["person_sk"] = df["code"]

        # Pick the final columns
        fact = df[[
            "person_sk", "club_sk",
            "has_mental_handicap", "has_parents_consent",
            "has_hap", "is_unified_partner", "certs_count",
        ]].copy()
        fact.insert(0, "cert_sk", range(1, len(fact) + 1))

        # Warn about empty club FKs
        nulls = fact["club_sk"].isna().sum()
        if nulls > 0:
            log(f"[gold.facts] WARNING: {nulls} cert rows have null club_sk")

        self.fact_certs = fact
        log(f"[gold.facts] fact_certifications: {len(fact)} rows")
        return self

    def save_one(self, df, name):
        """Save one fact table to the Gold folder."""
        GOLD_DIR.mkdir(parents=True, exist_ok=True)
        output_path = GOLD_DIR / f"{name}.csv"
        df.to_csv(output_path, index=False, encoding="utf-8")
        log(f"[gold.facts] saved {name}.csv")

    def save_all(self):
        """Save both fact tables."""
        self.save_one(self.fact_results, "fact_results")
        self.save_one(self.fact_certs, "fact_certifications")
        return self

    def run(self):
        """Build both fact tables and save them."""
        (self.build_fact_results()
             .build_fact_certifications()
             .save_all())
        return self.fact_results, self.fact_certs


def build_all(certs_df, results_df, dims):
    """Wrapper for main.py."""
    return FactBuilder(certs_df, results_df, dims).run()


if __name__ == "__main__":
    # Allow running this file on its own
    certs = pd.read_csv(SILVER_DIR / "certifications.csv")
    results = pd.read_csv(SILVER_DIR / "results.csv")
    dims = {
        name: pd.read_csv(GOLD_DIR / f"{name}.csv")
        for name in ["dim_club", "dim_person", "dim_sport",
                     "dim_event", "dim_place", "dim_date"]
    }
    build_all(certs, results, dims)
