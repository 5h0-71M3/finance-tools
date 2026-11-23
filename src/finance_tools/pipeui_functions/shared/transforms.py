"""Shared cleaning transforms, copied verbatim from otc-dq ``checks_clean.py``.

The Vantage sources (``STMVantageAccountCurrentResults256``, ``DataQualityLimitsSTMResults755``)
use these as prep steps. They used to come from ``~/Developer/otc-dq``, which analysts don't
have. pipeui identifies a function by name + class + return annotation (not file path), so
these copies resolve the same steps in an imported setup.

Keep names, signatures and return annotations identical to otc-dq: changing any of them mints
a new function id and detaches the existing steps (see pipeui function porting conventions).
"""
import pandas as pd


def aspen_fix_string_to_limit(coverage_field: pd.Series, premium_field: pd.Series = None) -> pd.Series:
    # (1) Initial try. We're assuming the limit just needs to be filled
    try:
        coverage_field = coverage_field.fillna(0)
        coverage_field = coverage_field.astype(float).astype(int)
    except ValueError:  # tells us that this is formatted as a string
        coverage_field = coverage_field.astype(str).fillna("0")

        # FORMATTING THE STRING TO MAKE IT NUMBER LIKE
        coverage_field = coverage_field.str.strip()  # handles leading whitespace
        coverage_field = coverage_field.str.rstrip("_")  # handles leading whitespace
        coverage_field = coverage_field.str.lower().replace("nan", "0")  # handles nan values
        coverage_field = coverage_field.str.replace("$", "")  # handles dollar signs
        coverage_field = coverage_field.str.replace(",", "")  # handles commas
        coverage_field = coverage_field.str.replace("_", "")  # handles leading whitespace
        coverage_field = coverage_field.str.replace('                                 -',
                                                    "")  # handling special case

        # (2) Second try. Once we made the string formats, let's see if it converts to a limit
        try:
            coverage_field = pd.to_numeric(coverage_field, errors="raise", downcast="integer")
            coverage_field = coverage_field.fillna(0)
            coverage_field = coverage_field.astype(float).astype(int)
        except Exception as e:  # tells us we are still running into issues
            print(f"From aspen_fix_string_to_limit: {e}")
            # Let's run it through built in formatters for extra security
            coverage_field = coverage_field.astype(float)
            coverage_field = coverage_field.fillna(0).astype(float).astype(int)
            print("HERE")

    # (3) optional parameter to allow us to correctly align the premium amounts
    if isinstance(premium_field, pd.Series):
        coverage_field = pd.Series(
            [
                abs(coverage) if tbp >= 0
                else abs(coverage) * -1
                for coverage, tbp in zip(coverage_field, premium_field)
            ]
        )
    return coverage_field


def format_limit_field(limit_field: pd.Series, absolute_value: bool = True) -> pd.Series:
    """Used primarily to clean limit fields and make their default values 0
    :return: Series with a properly formatted limit with nulls as 0
    """
    # BASE FORMATTING
    new_field = limit_field.fillna(0)
    new_field = new_field.astype(str).str.lower().str.replace("nan", "0")
    if absolute_value:
        new_field = new_field.str.lstrip("-", )
        new_field = new_field.str.replace("-", "0")
    new_field = new_field.astype(str).fillna("0")
    new_field = new_field.str.lstrip("$ ", )
    new_field = new_field.str.replace("$", "")
    new_field = new_field.str.replace("none", "0").str.replace("no", "0")
    new_field = new_field.str.replace(",", "").replace("", "0")
    new_field = new_field.str.strip()  # handles leading whitespace
    new_field = new_field.str.rstrip("_")  # handles leading whitespace
    new_field = new_field.str.lower().replace("nan", "0")  # handles nan values
    new_field = new_field.str.replace("$", "")  # handles dollar signs
    new_field = new_field.str.replace(",", "")  # handles commas
    new_field = new_field.str.replace("_", "")  # handles leading whitespace
    new_field = new_field.str.replace('                                 -', "")  # handling special case
    new_field = new_field.astype(float).abs()

    updated_field: pd.Series = pd.to_numeric(new_field, errors="raise", downcast="integer")
    updated_field = updated_field.astype(int)
    updated_field: pd.Series = updated_field.fillna(0)
    updated_field = updated_field.astype(int)

    return updated_field


def format_zip_column(zip_field: pd.Series) -> pd.Series:
    """
    Helps to retain the floating 0 in a string of zip codes.

    :param zip_field: The Pandas Series type that has the zip codes we want to update
    :return: a Series consisting of string zip codes with a leading zero maintained
    """
    return zip_field.astype(str).str.extract('(\\d+)', expand=False).str.zfill(5)


def format_percentage_column(percentage_field: pd.Series) -> pd.Series:
    """Formats a percentage column as a String with two decimal places and a percentage
    """
    percentage_field = percentage_field.fillna("0").str.rstrip('%').astype(float)
    return pd.Series([f"{round(float(val)):.2f}%" for val in percentage_field])


