"""
config.py - every setting for the library data pipeline, kept apart from the code that uses them.

The notebook loads this file with "from config import *", so each name below can be used as it is.
Only the four repository settings in the notebook's first cell are not here: the notebook needs
them to fetch this file from GitHub.
"""

import os

# ---- Folders and files ----
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))   # the repository folder (where this file is)
DATA_DIR = "/content/library_data"                          # where the raw CSVs are uploaded in Colab
FILES = {"branches": "branches.csv", "members": "members.csv", "items": "items.csv", "loans": "loans.csv"}
LAKE_DIR = os.path.join(PROJECT_DIR, "datalake")            # datalake/bronze, datalake/silver, datalake/gold

# ---- Git ----
GIT_NAME = "Aadit-5810228"
GIT_EMAIL = "Aadit-5810228@users.noreply.github.com"        # GitHub no-reply address, not a real email
COMMIT_MESSAGE = "Update bronze and silver layers"

# ---- Table structure ----
ID_COLUMNS = {"branches": "branch_id", "members": "member_id", "items": "item_id", "loans": "loan_id"}
CATEGORICAL_COLUMNS = {
    "branches": ["branch_name", "area"],
    "items": ["item_type", "category"],
    "loans": ["branch"],
    "members": ["age_band", "membership_type"],
}

# ---- Label fixes ----
LABEL_FIXES = {
    "category": {"non-fiction": "nonfiction", "non fiction": "nonfiction",
                 "childrens": "children", "children's": "children",
                 "films": "film", "ref.": "reference"},
    "age_band": {"<12": "under 12",
                 "12 - 17": "12-17", "12 to 17": "12-17",
                 "18 - 34": "18-34", "18 to 34": "18-34",
                 "35 - 59": "35-59", "35 to 59": "35-59",
                 "60 plus": "60+"},
}   # columns not listed here need no fix after lower case
BRANCHES = ["abbeygate", "brookfield", "castlemere", "dunmore", "elmstead",
            "fairholme", "greystone", "harlow green"]
ACCEPTED_LABELS = {
    "branch_name": BRANCHES,
    "area": ["north", "east", "south", "west"],
    "item_type": ["book", "audiobook", "dvd"],
    "category": ["fiction", "nonfiction", "children", "film", "reference"],
    "branch": BRANCHES,
    "age_band": ["under 12", "12-17", "18-34", "35-59", "60+"],
    "membership_type": ["junior", "standard", "concession"],
}

# ---- Dates ----
DATE_COLUMNS = {"members": ["join_date"],
                "loans": ["loan_date", "due_date", "return_date"]}   # branches.opened_year is a year, not a date
DATE_FORMATS_IN = ["%Y-%m-%d", "%d/%m/%Y", "%d %b %Y"]   # 2025-01-02, 02/01/2025, 02 jan 2025 (slash dates are day first)
DATE_FORMAT_OUT = "%d/%m/%Y"

# ---- Money and numbers ----
MONEY_COLUMNS = {"loans": ["fine_charged"], "items": ["replacement_cost"]}
CURRENCY_SYMBOL = "£"
NUMERIC_COLUMNS = {"loans": ["fine_charged"], "items": ["replacement_cost"]}
TOP_N = 5

# ---- Test expectations ----
EXPECTED_BLANK_RECORDS = {"items": 0, "loans": 258}
LOAN_LINKS = [("item_id", "items", "item_id"),
              ("member_id", "members", "member_id"),
              ("branch", "branches", "branch_name")]
