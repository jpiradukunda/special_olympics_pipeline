"""Clean the certifications file and save certifications.csv."""

import pandas as pd

from Helpers.config import BRONZE_DIR, CERTS_FILE, SILVER_DIR
from Helpers.utils import fix_gender, log


# The 4 certificate columns in the source file
CERT_COLUMNS = [
    "has_mental_handicap",
    "has_parents_consent",
    "has_hap",
    "is_unified_partner",
]

# Person types I want to keep on their own. Anything else goes to "Other".
COMMON_TYPES = {
    "Athlete", "Coach", "Unified Partner",
    "Staff", "Volunteer", "Head Coach",
}

# Fake DOB found in the file (6 people, all "born" on 1900-01-02).
# I treat this as missing so age stats are not broken.
FAKE_DOB = pd.Timestamp("1900-01-02")


def group_person_type(person_type):
    """Keep common person types, put the rest under 'Other'."""
    if pd.isna(person_type):
        return "Unknown"
    if person_type in COMMON_TYPES:
        return person_type
    return "Other"


class CertsCleaner:
    """Reads the certifications Excel file, cleans it, saves it."""

    def __init__(self):
        self.input_path = BRONZE_DIR / CERTS_FILE
        self.output_path = SILVER_DIR / "certifications.csv"
        self.df = None

    def read(self):
        """Load the Excel file."""
        log(f"[silver.certs] reading {CERTS_FILE}")
        self.df = pd.read_excel(self.input_path)
        log(f"[silver.certs] loaded {len(self.df)} rows")
        return self

    def rename_columns(self):
        """Give columns shorter snake_case names."""
        self.df = self.df.rename(columns={
            "Club": "club_name",
            "Code": "code",
            "Person type": "person_type",
            "Gender": "gender",
            "DOB": "dob",
            "Age": "age",
            "Mental Handicap (SOB has this certificate)": "has_mental_handicap",
            "Parents Consent (SOB has this certificate)": "has_parents_consent",
            "HAP (SOB has this certificate)": "has_hap",
            "Unified Partner (SOB has this certificate)": "is_unified_partner",
        })
        return self

    def drop_no_code(self):
        """Remove rows with no code. They are not usable."""
        rows_before = len(self.df)
        self.df = self.df.dropna(subset=["code"]).reset_index(drop=True)
        dropped = rows_before - len(self.df)
        if dropped > 0:
            log(f"[silver.certs] dropped {dropped} rows with no code")
        return self

    def fill_club(self):
        """Empty club becomes 'General' (people without a real club)."""
        self.df["club_name"] = self.df["club_name"].fillna("General")
        return self

    def clean_gender(self):
        """Make gender match the results file (Male / Female / Unknown)."""
        self.df["gender"] = self.df["gender"].apply(fix_gender)
        return self

    def clean_age(self):
        """Bad ages (less than 5 or more than 100) become empty."""
        self.df["age"] = self.df["age"].where(self.df["age"].between(5, 100))
        return self

    def clean_dob(self):
        """Convert DOB to a real date and remove the fake placeholder."""
        self.df["dob"] = pd.to_datetime(self.df["dob"], errors="coerce")
        fake_count = int((self.df["dob"] == FAKE_DOB).sum())
        if fake_count > 0:
            log(f"[silver.certs] removing {fake_count} placeholder "
                f"DOBs (1900-01-02)")
            self.df.loc[self.df["dob"] == FAKE_DOB, "dob"] = pd.NaT
        return self

    def clean_cert_flags(self):
        """Empty = 0, anything else = 1, for each certificate column."""
        for col in CERT_COLUMNS:
            self.df[col] = (self.df[col]
                            .fillna(0)
                            .astype(int)
                            .clip(0, 1))
        # Count how many certificates each person has (0 to 4)
        self.df["certs_count"] = self.df[CERT_COLUMNS].sum(axis=1)
        return self

    def group_types(self):
        """Group rare person types under 'Other'."""
        self.df["person_type"] = self.df["person_type"].apply(group_person_type)
        return self

    def save(self):
        """Write the cleaned data to certifications.csv."""
        SILVER_DIR.mkdir(parents=True, exist_ok=True)
        self.df.to_csv(self.output_path, index=False, encoding="utf-8")
        log(f"[silver.certs] wrote {self.output_path.name} "
            f"({len(self.df)} rows)")
        return self

    def run(self):
        """Run all the steps in order."""
        (self.read()
             .rename_columns()
             .drop_no_code()
             .fill_club()
             .clean_gender()
             .clean_age()
             .clean_dob()
             .clean_cert_flags()
             .group_types()
             .save())
        return self.df


def clean():
    """Wrapper for main.py."""
    return CertsCleaner().run()


if __name__ == "__main__":
    clean()
