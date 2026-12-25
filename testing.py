import numpy as np
import pandas as pd
from IPython.display import display

line = "=" * 100


def header(title):
    """
    Print a clearly separated section title.
    INPUT: title (str)
    OUTPUT: nothing returned; prints the title between ===== lines
    """
    print(f"\n{line}\n {title}\n{line}")


def show_result(name, bad_rows, note=""):
    """
    Print PASS/FAIL for one check and show the rows that break it.
    INPUT: name (str) - the check; bad_rows (DataFrame) - rows that break the rule; note (str) - optional comment
    OUTPUT: True if the check passed, False if not
    """
    passed = bad_rows.empty
    print(f"{'PASS' if passed else 'FAIL'}: {name} -> {len(bad_rows):,} rows break the rule {note}")
    if not passed:
        with pd.option_context("display.max_rows", None):
            display(bad_rows)
    return passed


def mislabel_checks(bronze, silver_tables, categorical_columns):
    """
    Mislabel checks: did the cleaning put every row under the right label, and do the labels make sense together?
    INPUT: bronze (dict of DataFrames); silver_tables (dict of DataFrames);
           categorical_columns (dict: table name -> list of label columns)
    OUTPUT: list of True/False, one per check
    """
    check_results = []

    # ---- Check 1: each raw spelling ends up as exactly one clean label ----
    header("CHECK 1: RAW SPELLING vs CLEAN LABEL (each raw value must map to exactly one clean label)")
    for name, cols in categorical_columns.items():
        for col in cols:
            raw, clean = bronze[name][col], silver_tables[name][col]   # same rows, same order
            table = pd.crosstab(raw.map(lambda v: f"'{v}'").rename(f"raw {col}"), clean.rename(f"clean {col}"))
            labels_per_raw = (table > 0).sum(axis=1)
            print(f"\n--- {name}.{col}: {len(table)} raw values -> {table.shape[1]} clean labels ---")
            with pd.option_context("display.max_rows", None):
                display(table)
            check_results.append(show_result(f"{name}.{col} one clean label per raw value",
                                             table[labels_per_raw != 1]))

    # ---- Check 2: no rows lost and every label count adds up ----
    header("CHECK 2: ROW COUNTS KEPT AND LABEL COUNTS RECONCILE")
    for name, cols in categorical_columns.items():
        b, s = bronze[name], silver_tables[name]
        same_rows = len(b) == len(s)
        print(f"\n{name}: bronze {len(b):,} rows | silver {len(s):,} rows | {'PASS' if same_rows else 'FAIL'}")
        check_results.append(same_rows)
        for col in cols:
            expected = pd.crosstab(b[col], s[col]).sum(axis=0)     # raw rows summed into each clean label
            actual = s[col].value_counts().reindex(expected.index)
            ok = expected.equals(actual) and expected.sum() == len(b)
            print(f"   {col:<16} label counts reconcile: {'PASS' if ok else 'FAIL'} "
                  f"(total {expected.sum():,} of {len(b):,})")
            check_results.append(ok)
    return check_results


def date_check(bronze, silver_tables, date_columns, parse_dates, date_formats_in, date_format_out):
    """
    Check: the earliest and latest date in each column are the same before (bronze) and after (silver) conversion.
    INPUT: bronze (dict of DataFrames); silver_tables (dict of DataFrames);
           date_columns (dict: table name -> list of date columns);
           parse_dates (function that reads text dates in several formats);
           date_formats_in (list of formats in bronze); date_format_out (format used in silver)
    OUTPUT: DataFrame with one row per date column and its PASS/FAIL
    """
    print(f"{line}\n DATE CHECK: EARLIEST AND LATEST DATE, BRONZE vs SILVER\n{line}")
    rows = []
    for name, cols in date_columns.items():
        for col in cols:
            raw = parse_dates(bronze[name][col], date_formats_in)                       # original values
            new = pd.to_datetime(silver_tables[name][col], format=date_format_out, errors="coerce")  # converted values
            rows.append({
                "column": f"{name}.{col}",
                "bronze_earliest": f"{raw.min():%d/%m/%Y}", "silver_earliest": f"{new.min():%d/%m/%Y}",
                "bronze_latest": f"{raw.max():%d/%m/%Y}", "silver_latest": f"{new.max():%d/%m/%Y}",
                "dates_bronze": int(raw.notna().sum()), "dates_silver": int(new.notna().sum()),
                "result": "PASS" if raw.min() == new.min() and raw.max() == new.max()
                          and raw.notna().sum() == new.notna().sum() else "FAIL",
            })
    date_check = pd.DataFrame(rows)
    display(date_check)

    # PASS/FAIL for each column, then one overall result
    for _, r in date_check.iterrows():
        print(f"{r['result']}: {r['column']} earliest {r['silver_earliest']}, latest {r['silver_latest']}, "
              f"{r['dates_silver']:,} dates")
    print(f"\n{line}\n OVERALL: {'PASS' if (date_check['result'] == 'PASS').all() else 'FAIL'}   |   "
          f"{(date_check['result'] == 'PASS').sum()} of {len(date_check)} date columns consistent\n{line}")
    return date_check


def money_check(bronze, silver_tables, money_columns, currency_symbol):
    """
    Check: every money value is the same number as in bronze, and the missing entries are still missing.
    INPUT: bronze (dict of DataFrames); silver_tables (dict of DataFrames);
           money_columns (dict: table name -> list of money columns); currency_symbol (str)
    OUTPUT: DataFrame with one row per money column and its PASS/FAIL
    """
    print(f"{line}\n MONEY CHECK: BRONZE vs SILVER\n{line}")
    rows = []
    for name, cols in money_columns.items():
        for col in cols:
            raw = bronze[name][col].str.strip()
            raw_values = pd.to_numeric(raw.str.replace(currency_symbol, "", regex=False), errors="coerce")
            new = silver_tables[name][col]
            same_value = ((raw_values - new).abs() < 1e-9) | (raw_values.isna() & new.isna())
            rows.append({
                "column": f"{name}.{col}",
                "with_symbol_bronze": int(raw.str.contains(currency_symbol, regex=False).sum()),
                "numeric_silver": pd.api.types.is_numeric_dtype(new),
                "missing_bronze": int((raw == "").sum()), "missing_silver": int(new.isna().sum()),
                "values_changed": int((~same_value).sum()),
            })
            r = rows[-1]
            r["result"] = "PASS" if (r["numeric_silver"] and r["missing_bronze"] == r["missing_silver"]
                                     and r["values_changed"] == 0) else "FAIL"
    money_check = pd.DataFrame(rows)
    display(money_check)

    # PASS/FAIL for each column, then one overall result
    for _, r in money_check.iterrows():
        print(f"{r['result']}: {r['column']} symbol removed from {r['with_symbol_bronze']} values, "
              f"{r['missing_silver']} missing entries kept, {r['values_changed']} values changed")
    print(f"\n{line}\n OVERALL: {'PASS' if (money_check['result'] == 'PASS').all() else 'FAIL'}   |   "
          f"{(money_check['result'] == 'PASS').sum()} of {len(money_check)} money columns consistent\n{line}")
    return money_check


def daily_charge_rate(silver_tables):
    """
    Daily charge rate: fine divided by the number of days the item was returned late, by item type.
    INPUT: silver_tables (dict of DataFrames; uses loans and items)
    OUTPUT: DataFrame of late returns with a fine and their rate per day
    """
    loans = silver_tables["loans"]
    due = pd.to_datetime(loans["due_date"], format="%d/%m/%Y", errors="coerce")
    returned = pd.to_datetime(loans["return_date"], format="%d/%m/%Y", errors="coerce")

    rates = pd.DataFrame({"loan_id": loans["loan_id"], "item_id": loans["item_id"],
                          "days_late": (returned - due).dt.days,
                          "fine_charged": loans["fine_charged"]})
    rates = rates[(rates["days_late"] > 0) & (rates["fine_charged"] > 0)]    # late returns that were fined
    rates["rate_per_day"] = (rates["fine_charged"] / rates["days_late"]).round(2)
    rates = rates.merge(silver_tables["items"][["item_id", "item_type"]], on="item_id", how="left")
    rates["item_type"] = rates["item_type"].fillna("item not in items table")

    print(f"{line}\n DAILY CHARGE RATE   |   {len(rates):,} late returns with a fine\n{line}")
    display(pd.crosstab(rates["rate_per_day"], rates["item_type"], margins=True, margins_name="total"))

    print("\nMost common daily charge rate per item type:")
    for item_type, group in rates.groupby("item_type"):
        most_common = " / ".join(f"£{r:.2f}" for r in group["rate_per_day"].mode())   # shows all rates if tied
        print(f"   {item_type:<24} {most_common} per day   ({len(group):,} loans)")
    return rates


def fine_logic_test(silver_tables):
    """
    Logical test: a fine is only given when the item was returned after the due date.
    INPUT: silver_tables (dict of DataFrames; uses loans)
    OUTPUT: DataFrame of fined loans that were not returned after the due date
    """
    loans = silver_tables["loans"]
    due = pd.to_datetime(loans["due_date"], format="%d/%m/%Y", errors="coerce")
    returned = pd.to_datetime(loans["return_date"], format="%d/%m/%Y", errors="coerce")

    fined = loans["fine_charged"] > 0
    returned_late = returned > due                       # False when on time, early or not returned yet

    print(f"{line}\n LOGICAL TEST: FINES ONLY WHEN THE RETURN IS AFTER THE DUE DATE\n{line}")
    display(pd.crosstab(np.where(returned.isna(), "not returned", np.where(returned_late, "returned late", "returned on time")),
                        np.where(fined, "fined", "not fined"), rownames=["return"], colnames=["fine"], margins=True))

    bad_rows = loans[fined & ~returned_late]
    print(f"\n{'PASS' if bad_rows.empty else 'FAIL'}: {len(bad_rows):,} fined loans were not returned after the due date")
    if not bad_rows.empty:
        display(bad_rows)
    return bad_rows


def no_data_loss_check(bronze, silver_tables, silver_summary, id_columns):
    """
    Check: no data was lost when the duplicates were dropped.
    INPUT: bronze (dict of DataFrames); silver_tables (dict of DataFrames, after dropping duplicates);
           silver_summary (DataFrame of counts from the duplicate recheck, before dropping);
           id_columns (dict: table name -> ID column)
    OUTPUT: DataFrame with one row per table and its PASS/FAIL
    """
    print(f"{line}\n NO DATA LOSS CHECK: SILVER TABLES AFTER DROPPING DUPLICATES\n{line}")
    before = silver_summary.set_index("table")          # counts from the duplicate recheck, before dropping
    rows = []
    for name, df in silver_tables.items():
        id_col = id_columns[name]
        b = before.loc[f"silver_{name}"]
        bronze_ids = set(bronze[name][id_col].str.strip().str.lower())
        r = {"table": f"silver_{name}",
             "records_before": int(b["records"]),
             "duplicates_found": int(b["exact_duplicate_records"]),
             "records_dropped": int(b["records"]) - len(df),
             "records_after": len(df),
             "distinct_ids_before": int(b["distinct_ids"]),
             "distinct_ids_after": df[id_col].nunique(),
             "ids_missing_vs_bronze": len(bronze_ids - set(df[id_col])),
             "duplicates_left": int(df.duplicated().sum() + df[id_col].duplicated().sum())}
        r["result"] = "PASS" if (r["records_dropped"] == r["duplicates_found"]
                                 and r["distinct_ids_after"] == r["distinct_ids_before"] == r["records_after"]
                                 and r["ids_missing_vs_bronze"] == 0 and r["duplicates_left"] == 0) else "FAIL"
        rows.append(r)
    dedup_check = pd.DataFrame(rows)
    display(dedup_check)

    # PASS/FAIL for each table, then one overall result
    for _, r in dedup_check.iterrows():
        print(f"{r['result']}: {r['table']} dropped {r['records_dropped']:,} duplicates, kept all "
              f"{r['distinct_ids_after']:,} IDs, {r['ids_missing_vs_bronze']} IDs lost, {r['duplicates_left']} duplicates left")
    print(f"\n{line}\n OVERALL: {'PASS' if (dedup_check['result'] == 'PASS').all() else 'FAIL'}   |   "
          f"{(dedup_check['result'] == 'PASS').sum()} of {len(dedup_check)} tables without data loss\n{line}")
    return dedup_check


def blank_entries_test(silver_tables, expected_blank_records, find_na):
    """
    Test: each table has exactly the expected number of records with at least one blank column.
    INPUT: silver_tables (dict of DataFrames);
           expected_blank_records (dict: table name -> expected records with a blank);
           find_na (function that marks NaN, empty or only-space entries as True)
    OUTPUT: DataFrame with one row per table and its PASS/FAIL
    """
    print(f"{line}\n BLANK ENTRIES TEST\n{line}")
    rows = []
    for name, expected in expected_blank_records.items():
        blanks = find_na(silver_tables[name])            # True where an entry is NaN, empty or only spaces
        per_column = blanks.sum()
        found = int(blanks.any(axis=1).sum())            # records with at least one blank column
        rows.append({"table": f"silver_{name}", "expected_records_with_blanks": expected,
                     "records_with_blanks": found, "blanks_by_column": per_column[per_column > 0].to_dict(),
                     "result": "PASS" if found == expected else "FAIL"})
    blank_test = pd.DataFrame(rows)
    display(blank_test)

    for _, r in blank_test.iterrows():
        print(f"{r['result']}: {r['table']} has {r['records_with_blanks']:,} records with a blank entry "
              f"(expected {r['expected_records_with_blanks']})")
    print(f"\n{line}\n OVERALL: {'PASS' if (blank_test['result'] == 'PASS').all() else 'FAIL'}\n{line}")
    return blank_test


def link_check(silver_tables, loan_links):
    """
    Logic check: every item ID, member ID and branch name in the loans table exists in its own table.
    INPUT: silver_tables (dict of DataFrames);
           loan_links (list of (loans column, table name, table column))
    OUTPUT: DataFrame with one row per link and its PASS/FAIL
    """
    loans = silver_tables["loans"]
    link_results = []
    for loan_col, table, table_col in loan_links:
        missing = loans[~loans[loan_col].isin(silver_tables[table][table_col])]
        link_results.append({"loans column": loan_col, "checked against": f"silver_{table}.{table_col}",
                             "values not found": missing[loan_col].nunique(), "loans affected": len(missing),
                             "result": "PASS" if missing.empty else "FAIL"})
        print(f"\n{line}\n loans.{loan_col} -> silver_{table}.{table_col}   |   "
              f"{missing[loan_col].nunique()} values not found in {len(missing):,} loans\n{line}")
        if not missing.empty:
            with pd.option_context("display.max_rows", None):
                display(missing[loan_col].value_counts().sort_index().rename_axis(loan_col).reset_index(name="loans"))

    print(f"\n{line}\n SUMMARY\n{line}")
    link_check = pd.DataFrame(link_results)
    display(link_check)
    print(f"\nOVERALL: {'PASS' if (link_check['result'] == 'PASS').all() else 'FAIL'}")
    return link_check


def date_logic_check(silver_tables):
    """
    Logic check: the due date is after the loan date, and the return date is not before the loan date.
    Loans with a missing return date are ignored for the second rule.
    INPUT: silver_tables (dict of DataFrames; uses loans)
    OUTPUT: DataFrame with one row per rule and its PASS/FAIL
    """
    loans = silver_tables["loans"]
    loan_date = pd.to_datetime(loans["loan_date"], format="%d/%m/%Y", errors="coerce")
    due = pd.to_datetime(loans["due_date"], format="%d/%m/%Y", errors="coerce")
    returned = pd.to_datetime(loans["return_date"], format="%d/%m/%Y", errors="coerce")

    date_rules = {
        "due date is after the loan date": loans[~(due > loan_date)],
        "return date is not before the loan date": loans[returned.notna() & (returned < loan_date)],   # missing returns ignored
    }

    date_rule_results = []
    for rule, bad_rows in date_rules.items():
        result = "PASS" if bad_rows.empty else "FAIL"
        date_rule_results.append({"rule": rule, "records_breaking_rule": len(bad_rows), "result": result})
        print(f"\n{line}\n {result}: {rule}   |   {len(bad_rows):,} records break the rule\n{line}")
        if not bad_rows.empty:
            with pd.option_context("display.max_rows", None):
                display(bad_rows)

    print(f"\n{line}\n SUMMARY\n{line}")
    date_rule_check = pd.DataFrame(date_rule_results)
    display(date_rule_check)
    print(f"\nOVERALL: {'PASS' if (date_rule_check['result'] == 'PASS').all() else 'FAIL'}")
    return date_rule_check

def gold_loans_check(silver_tables, gold_loans):
    """
    Check: gold_loans has the same number of records and unique loan IDs as the silver loans.
    INPUT: silver_tables (dict of DataFrames; uses loans); gold_loans (DataFrame)
    OUTPUT: DataFrame with one row per check and its PASS/FAIL
    """
    loans = silver_tables["loans"]
    gold_check = pd.DataFrame({
        "check": ["records", "unique loan IDs"],
        "silver_loans": [len(loans), loans["loan_id"].nunique()],
        "gold_loans": [len(gold_loans), gold_loans["loan_id"].nunique()],
    })
    gold_check["result"] = np.where(gold_check["silver_loans"] == gold_check["gold_loans"], "PASS", "FAIL")

    print(f"{line}\n GOLD LOANS CHECK: SILVER vs GOLD\n{line}")
    display(gold_check)
    print(f"\nOVERALL: {'PASS' if (gold_check['result'] == 'PASS').all() else 'FAIL'}")
    return gold_check

def area_check(gold_loans):
    """
    Check: every loan in gold_loans has an area.
    INPUT: gold_loans (DataFrame)
    OUTPUT: True if no area is missing, False if not
    """
    print(f"{line}\n AREA CHECK: NO MISSING VALUES\n{line}")
    missing = gold_loans["area"].isna() | (gold_loans["area"].astype(str).str.strip() == "")
    return show_result("gold_loans.area has no missing values", gold_loans[missing])

def unknown_items_check(silver_tables, gold_loans):
    """
    Check: item_type and category are "unknown" for loans whose item is not in the items table, and only for those.
    INPUT: silver_tables (dict of DataFrames; uses items); gold_loans (DataFrame)
    OUTPUT: True if the check passed, False if not
    """
    not_found = ~gold_loans["item_id"].isin(silver_tables["items"]["item_id"])
    unknown = gold_loans[["item_type", "category"]] == "unknown"
    bad_rows = gold_loans[(not_found & ~unknown.all(axis=1)) | (~not_found & unknown.any(axis=1))]

    print(f"{line}\n UNKNOWN ITEMS CHECK   |   {not_found.sum():,} loans with an item not in the items table\n{line}")
    return show_result("item_type and category are 'unknown' only for items not found", bad_rows)

def loan_month_check(gold_loans):
    """
    Check: every loan in gold_loans has a loan month.
    INPUT: gold_loans (DataFrame)
    OUTPUT: True if no loan month is missing, False if not
    """
    print(f"{line}\n LOAN MONTH CHECK: NO MISSING VALUES\n{line}")
    missing = gold_loans["loan_month"].isna() | (gold_loans["loan_month"].astype(str).str.strip() == "")
    return show_result("gold_loans.loan_month has no missing values", gold_loans[missing])

def days_check(gold_loans):
    """
    Check: days_late is above 0 for every late loan, and days_overdue is above 0 for every outstanding loan.
    INPUT: gold_loans (DataFrame)
    OUTPUT: True if both checks passed, False if not
    """
    late = gold_loans[gold_loans["return_status"] == "late"]
    outstanding = gold_loans[gold_loans["return_status"] == "outstanding"]

    print(f"{line}\n DAYS CHECK   |   {len(late):,} late loans, {len(outstanding):,} outstanding loans\n{line}")
    late_ok = show_result("days_late is above 0 for late loans", late[~(late["days_late"] > 0)])
    overdue_ok = show_result("days_overdue is above 0 for outstanding loans", outstanding[~(outstanding["days_overdue"] > 0)])
    return late_ok and overdue_ok

def branch_monthly_check(gold_loans, gold_branch_monthly):
    """
    Check: the loans and borrowing members in gold_branch_monthly add up to gold_loans.
    INPUT: gold_loans (DataFrame); gold_branch_monthly (DataFrame)
    OUTPUT: DataFrame with one row per check and its PASS/FAIL
    """
    members = gold_loans[["branch", "loan_month", "member_id"]].drop_duplicates()   # each member once per branch per month
    monthly_check = pd.DataFrame({
        "check": ["unique loans", "unique members per branch per month"],
        "gold_loans": [gold_loans["loan_id"].nunique(), len(members)],
        "gold_branch_monthly": [gold_branch_monthly["loans"].sum(), gold_branch_monthly["borrowing_members"].sum()],
    })
    monthly_check["result"] = np.where(monthly_check["gold_loans"] == monthly_check["gold_branch_monthly"], "PASS", "FAIL")

    print(f"{line}\n BRANCH MONTHLY CHECK: GOLD_LOANS vs GOLD_BRANCH_MONTHLY\n{line}")
    display(monthly_check)
    print(f"\nOVERALL: {'PASS' if (monthly_check['result'] == 'PASS').all() else 'FAIL'}")
    return monthly_check
