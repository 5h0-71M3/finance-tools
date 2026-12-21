"""Day-level checks on the BDX files in ``Account Current/<month>/Day N`` (``finance-tools bdx-checks``).

Add a check by writing ``fn(df, name, tolerance) -> list[CheckResult]`` in ``checks.py`` and listing
it in ``CHECKS``; the report picks it up.
"""
