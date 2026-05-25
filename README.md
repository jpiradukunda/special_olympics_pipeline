# Special Olympics Belgium - Data Pipeline

Simple Python pipeline that cleans the raw SOB Excel files and builds
a star schema for Power BI. Uses the Microsoft medallion structure
(Bronze -> Silver -> Gold).

## How to run

```bash
pip install -r requirements.txt
python main.py
```

Takes about 15 seconds. The clean files go to `Data/Gold/` as CSV
files that Power BI can read directly.

## Folder structure

```
special_olympics_pipeline/
├── Data/
│   ├── Bronze/    raw .xlsx files (never changed)
│   ├── Silver/    cleaned files, one per source
│   └── Gold/      star schema: 6 dimensions + 2 facts
├── Helpers/
│   ├── config.py  paths and lookup tables
│   └── utils.py   small functions + validation checks
├── Pipelines/
│   ├── silver_clubs.py     clean the clubs file
│   ├── silver_certs.py     clean the certifications file
│   ├── silver_results.py   clean the 9 yearly result files
│   ├── gold_dims.py        build the 6 dimension tables
│   └── gold_facts.py       build the 2 fact tables
├── main.py        runs everything in order
└── README.md      this file
```

## Before you run

Put the raw Excel files into `Data/Bronze/`:
  - Thomas More Data Clubs.xlsx
  - Thomas More Data Certifications.xlsx
  - Thomas More Results 2015.xlsx ... 2025.xlsx (9 files)

## Running one step at a time

Each script has a `clean()` or `build_all()` function. You can run
any of them on their own:

```bash
python -m Pipelines.silver_clubs    # just clean the clubs file
python -m Pipelines.gold_dims       # just rebuild the dimensions
```

## What you get in Data/Gold/

| File | Description |
| --- | --- |
| dim_club.csv | Clubs with clean country / province / region |
| dim_person.csv | Athletes, coaches, staff (one row per Code) |
| dim_sport.csv | Sports with team or individual flag |
| dim_event.csv | Unique events per sport |
| dim_place.csv | Rank codes, DQ codes, DNX codes |
| dim_date.csv | One row per year (includes pandemic gap 2020, 2021) |
| fact_results.csv | Every competition result (2015 - 2025) |
| fact_certifications.csv | Certificate snapshot per person |

## Data quality fixes (from the audit)

The pipeline includes fixes for problems I found in the source data:
  - Hours format in cycling times (`1 hr, 58 min, 20 sec`) was being
    parsed wrong - the hours were dropped. Fixed.
  - Some events had `(copy of)` duplicates from the ERP - now merged.
  - Province typos (`Babant Wallon`, `BRUSSEL`, trailing spaces) were
    making 13 clubs show as "Unknown" region. Fixed.
  - The DQ-HE disqualification code was written two ways
    (`DQ-HE` and `DQ: HE`). Now normalized to one.
  - Placeholder birth dates (1900-01-02) for 6 people are now treated
    as missing.
  - New columns `has_placement` and `round_type` added to fact_results
    so the dashboard can compute the correct DQ % and answer the
    "20% rule" question.

## AI usage note

I used AI as a coding assistant for code structure, regex patterns,
and the data audit. I never uploaded athlete or club data to AI tools
- only generic descriptions of column names and formats. I reviewed
every output and checked the row counts against the raw Excel files
myself.
