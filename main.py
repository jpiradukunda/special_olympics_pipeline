"""Run my Special Olympics pipeline."""

import time

from Helpers.config import GOLD_DIR, SILVER_DIR
from Helpers.utils import log, validate_pipeline
from Pipelines.silver_clubs import ClubsCleaner
from Pipelines.silver_certs import CertsCleaner
from Pipelines.silver_results import ResultsCleaner
from Pipelines.gold_dims import DimensionBuilder
from Pipelines.gold_facts import FactBuilder


class Pipeline:
    """The full Special Olympics pipeline (Bronze -> Silver -> Gold)."""

    def __init__(self):
        # The cleaned tables go here as we build them
        self.clubs = None
        self.certs = None
        self.results = None
        self.dims = None
        self.fact_results = None
        self.fact_certs = None

    def make_folders(self):
        """Create the output folders if they don't exist."""
        # (They can disappear after a zip / unzip)
        SILVER_DIR.mkdir(parents=True, exist_ok=True)
        GOLD_DIR.mkdir(parents=True, exist_ok=True)
        return self

    def run_silver(self):
        """Clean the 3 raw source files."""
        log("Silver files")
        self.clubs = ClubsCleaner().run()
        self.certs = CertsCleaner().run()
        self.results = ResultsCleaner().run()
        return self

    def run_gold_dims(self):
        """Build the 6 dimension tables."""
        log("Gold dimension files")
        self.dims = DimensionBuilder(
            self.clubs, self.certs, self.results
        ).run()
        return self

    def run_gold_facts(self):
        """Build the 2 fact tables."""
        log("Gold fact files")
        self.fact_results, self.fact_certs = FactBuilder(
            self.certs, self.results, self.dims
        ).run()
        return self

    def validate(self):
        """Run all the validation checks at the end."""
        # Small checks so I know the output is safe for Power BI.
        validate_pipeline(
            self.clubs, self.certs, self.results,
            self.dims, self.fact_results, self.fact_certs,
        )
        return self

    def run(self):
        """Run every step in order."""
        (self.make_folders()
             .run_silver()
             .run_gold_dims()
             .run_gold_facts()
             .validate())


def main():
    """Entry point. Builds and runs the pipeline."""
    start_time = time.time()
    Pipeline().run()
    log(f"Finished in {time.time() - start_time:.1f} seconds")


if __name__ == "__main__":
    main()
