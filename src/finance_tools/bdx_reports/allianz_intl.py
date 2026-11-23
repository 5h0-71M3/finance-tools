"""Allianz international account current files in pipeui (Day 5: Australia in both formats, Germany,
Denmark; Day 10: France, Sweden, UK Branch of GmbH), and HDI Australia (Day 10: AUS format and
Canada format, same Australia gate on HDI Quota Share, one file each, not split): the one-time
wiring, and checks of a build against the files that were sent.

Each country's NetSuite search (full history) is a pipeui report joined to the month's Master (raw),
the PolicyList (prepped to ``PL Internal ID`` / ``PL Arch Segment``) and, for the EU countries, the
Germany report for Allianz (Looker 4440, prepped to ``Looker *``). Its function set
(``pipeui_functions/allianz_intl/transforms.py``) gates the Master rows, ports otc's formatting and
sets ``Book``; the outputs write the "New Allianz" split (Runoff / Sub1bn / 1bn+, Australia's
Runoff / Non-LM / LM) and a control file (Data → the report → Outputs → Build output files).

Australia's UK format is special: its NetSuite search ("Allianz AUS AC (UK format)") also feeds the
MSIG address join, which needs it prefixed (``Addr *``) so nothing collides with MSIG's columns.
Every report built on a source starts from the source's prepped data, so the prep now renames
**every** column to ``Addr *`` (a superset of what MSIG reads), and the UK-format files do their
joins and set as report steps, keyed on ``Addr Internal ID``; ``allianz_aus_uk_master_gate``
restores the names. The other reports get the same shape from a first prep step,
``allianz_intl_prefix`` (``AC *``), so the raw Master join never collides with an Account Current column.

Nothing here changes Allianz US: its report, its functions and the Master's ``allianz_master_columns``
step are untouched, and the 9/1/2026 Runoff cutoff only applies to these reports.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from finance_tools.bdx_reports import allianz_us as A
from finance_tools.bdx_reports import msig_aus as M
from finance_tools.pipeui_functions.allianz_intl import transforms as T

TRANSFORMS_FILE = "pipeui_functions/allianz_intl/transforms.py"
KEY = "Internal ID"

POLICYLIST_REPORT = "BDX Policy List"
POLICYLIST_SAMPLE = "PolicyList407.csv"
POLICYLIST_PREP = {
    "rename": {"renames": {KEY: "PL Internal ID", "Arch Segment": "PL Arch Segment"}},
    "select_columns": {"columns": ["PL Internal ID", "PL Arch Segment"], "excluded": []},
}
"""The PolicyList (749k rows) trimmed with SQL built-ins to the segment the split falls back on until
the Master carries ``Arch Segment``. Nothing else uses the PolicyList report."""

LOOKER_REPORT = "Germany report for Allianz"
LOOKER_SAMPLE = "Germany report for Allianz (incl. Premium) 2026-11-04T1111.csv"
_LOOKER_RENAMES = {
    T.LOOKER_KEY: f"{T.LOOKER_PREFIX} {T.LOOKER_KEY}",
    **{src: f"{T.LOOKER_PREFIX} {dst}" for src, dst in T.LOOKER_TAX_COLUMNS.items()},
    T.LOOKER_SLOVENIA[0]: f"{T.LOOKER_PREFIX} {T.LOOKER_SLOVENIA[1]}",
    **{src: f"{T.LOOKER_PREFIX} {dst}" for src, dst in T.LOOKER_SUBLIMITS.items()},
}
LOOKER_PREP = {
    "rename": {"renames": _LOOKER_RENAMES},
    "select_columns": {"columns": list(_LOOKER_RENAMES.values()), "excluded": []},
}

# ── each send's columns, in order (the latest send of each: Oct 2026 Day 5, Sept 2026 Day 10) ──
AUS_UK_COLUMNS: tuple[str, ...] = (  # 88, AllianzAUSAccountCurrentResults - 2026.10 (UK Format).csv
    'Internal ID', 'External ID', 'Insured Name', 'Insured Primary URL', 'Policy Type', 'Module', 'Full Policy',
    'Coalition Policy Number', 'Policy Effective Date', 'Policy Expiration Date', 'Transaction Effective Date',
    'Transaction Type', 'Transaction Description', 'Transaction Effective (Bind) Date', 'Aggregate Total Limit',
    'Total Limit', 'Allianz Quota Share %', 'Allianz Limit of Liability', 'SIR / Attachment Point',
    'Total Bound Premium', 'Allianz Bound Premium', 'Total Earned Premium', 'Total Unearned Premium',
    'Coalition Commission %', 'Allianz Commission to Coalition', 'Allianz Net Premium', 'Broker',
    'Broker Address', 'Broker City', 'Broker State', 'Broker Zip Code', 'Broker Reported License Number',
    'Reported License Entity / Individual', 'Coalition Secondary Review', 'Carrier Referral',
    'Account Current Month End', 'Current Month End', 'Policy Status Indicator', 'Comments',
    'Insured Address Line 1', 'Insured Address Line 2', 'Insured City', 'Insured State', 'Insured Zip Code',
    'Revenue', 'Gross Profit / Net Revenue', 'Industry', 'GICS Code', 'Network and Information Security',
    'Regulatory Fines and Penalties', 'Multimedia Content', 'PCI Fines and Assessments', 'Breach Response',
    'Crisis Management and Public Relationship', 'Cyber Extortion', 'Business Interruption And Extra Expense',
    'Digital Asset Restoration', 'Funds Transfer Fraud', 'Reputation Repair', 'BI/PD - Third Party',
    'BI/PD - First Party', 'Pollution', 'Computer Replacement', 'Technology E&O', 'Service Fraud',
    'Reputational Harm Loss', 'Enhanced Waiting Period (Y/N)', 'TCPA', 'Insurance Program', 'Market',
    'Retroactive Date', 'Renewal of Policy', 'Currency', 'Retroactive Short Date', 'Extended Reporting Period',
    'ERP Tail Date', 'Country', 'Primary Carrier', 'Excess Layer', 'Proof of Loss Preparation Expenses',
    'Invoice Manipulation Sublimit', 'Phishing Sublimit', 'Funds Transfer Liability Sublimit',
    'Criminal Reward Sublimit', 'Court Attendance Sublimit', 'MPL Sublimit', 'Breach Response Cost',
    'System Integrity Restoration',
)
AUS_COLUMNS: tuple[str, ...] = (  # 49, AllianzAUSAccountCurrentResults - 2026.10 (AUS Format).csv
    'Internal ID', 'Insured Name', 'Trading As', 'Client ID', 'Coalition Policy Number',
    'Policy Effective Date', 'Policy Expiration Date', 'Policy Product Type', 'Policy Product Class',
    'Transaction Type', 'Transaction Effective Date', 'Sum Insured / Policy Limits', 'Excess', 'State of Risk',
    'Risk Postcode', 'Annual Gross Written Premium', 'Gross Commission', 'Annual GST', 'Australia NSW SD',
    'Australia QLD SD', 'Australia ACT SD', 'Australia VIC SD', 'Australia NT SD', 'Australia SA SD',
    'Australia WA SD', 'Australia TAS SD', 'Australia Overseas SD', 'Distribution Channel', 'Payment Terms',
    'Broker Name', 'Broker ABN', 'Insured ABN', 'Insured GST Status', 'Policy Type', 'Gross Premium Amount',
    'Base Premium Amount', 'Premium GST', 'Stamp Duty Total', 'Broker ID', 'Commission / Brokerage Amount',
    'GWP ACT Premium', 'GWP NSW Premium', 'GWP NT Premium', 'GWP Overseas Premium', 'GWP QLD Premium',
    'GWP SA Premium', 'GWP TAS Premium', 'GWP VIC Premium', 'GWP WA Premium',
)
DE_COLUMNS: tuple[str, ...] = (  # 108, the Oct New Allianz Germany splits (sent 11/6: no Notes column)
    'Internal ID', 'External ID', 'Insured Name', 'Insured Primary URL', 'Policy Type', 'Module',
    'Full Policy', 'Coalition Policy Number', 'Policy Effective Date', 'Policy Expiration Date',
    'Transaction Effective Date', 'Transaction Type', 'Transaction Description',
    'Transaction Effective (Bind) Date', 'Aggregate Total Limit', 'Allianz Quota Share %',
    'Allianz Limit of Liability', 'SIR / Attachment Point', 'Total Bound Premium', 'Allianz Bound Premium',
    'Total Earned Premium', 'Total Unearned Premium', 'Coalition Commission %',
    'Allianz Commission to Coalition', 'Allianz Net Premium', 'Broker', 'Broker Address', 'Broker City',
    'Broker State', 'Broker Zip Code', 'Broker Reported License Number', 'Reported License Entity / Individual',
    'Coalition Secondary Review', 'Carrier Referral', 'Account Current Month End', 'Current Month End',
    'Policy Status Indicator', 'Comments', 'Insured Address Line 1', 'Insured Address Line 2', 'Insured City',
    'Insured State', 'Insured Zip Code', 'Revenue', 'Gross Profit / Net Revenue', 'Industry', 'GICS Code',
    'Enhanced Waiting Period (Y/N)', 'TCPA', 'Insurance Program', 'Market', 'Retroactive Date',
    'Renewal of Policy', 'Currency', 'Retroactive Short Date', 'Extended Reporting Period', 'ERP Tail Date',
    'Country', 'Primary Carrier', 'Excess Layer', 'Network and Information Security',
    'Regulatory Fines and Penalties', 'Multimedia Content', 'PCI Fines and Assessments', 'Breach Response',
    'Crisis Management and Public Relationship', 'Cyber Extortion', 'Business Interruption And Extra Expense',
    'Digital Asset Restoration', 'Funds Transfer Fraud', 'Reputation Repair', 'BI/PD - Third Party',
    'BI/PD - First Party', 'Pollution', 'Computer Replacement', 'Technology E&O', 'Service Fraud',
    'Reputational Harm Loss', 'Proof of Loss Preparation Expenses', 'Invoice Manipulation Sublimit',
    'Phising Sublimit', 'Funds Transfer Liability Sublimit', 'Criminal Reward Sublimit',
    'Court Attendance Sublimit', 'MPL Sublimit', 'Breach Response Cost', 'Systems Integrity Restoration',
    'System Improvement Sublimit', 'Business Interruption Sublimit', 'AT Tax Amount', 'BE Tax Amount',
    'BG Tax Amount', 'CY Tax Amount', 'DE Tax Amount', 'DK Tax Amount', 'ES Tax Amount', 'FI Tax Amount',
    'FR Tax Amount', 'GR Tax Amount', 'HU Tax Amount', 'IE Tax Amount', 'IT Tax Amount', 'LU Tax Amount',
    'MT Tax Amount', 'NL Tax Amount', 'PT Tax Amount', 'SK Tax Amount', 'SL Tax Amount',
)
DK_COLUMNS: tuple[str, ...] = DE_COLUMNS[:-1]
"""107, the Oct New Allianz Denmark splits: Germany's columns without SL Tax Amount."""
FR_COLUMNS: tuple[str, ...] = (  # 109, AllianzFRAccountCurrentResults-September 2026.xlsx (without the Segment added Oct 28)
    'Internal ID', 'External ID', 'Insured Name', 'Insured Primary URL', 'Policy Type', 'Module', 'Full Policy',
    'Coalition Policy Number', 'Policy Effective Date', 'Policy Expiration Date', 'Transaction Effective Date',
    'Transaction Type', 'Transaction Description', 'Transaction Effective (Bind) Date', 'Aggregate Total Limit',
    'Total Limit', 'Allianz Quota Share %', 'Allianz Limit of Liability', 'SIR / Attachment Point',
    'Total Bound Premium', 'Allianz Bound Premium', 'Allianz Total Taxes & Levies', 'Total Earned Premium',
    'Total Unearned Premium', 'Coalition Commission %', 'Allianz Commission to Coalition',
    'Allianz Net Premium', 'Broker', 'Broker Address', 'Broker City', 'Broker State', 'Broker Zip Code',
    'Broker Reported License Number', 'Reported License Entity / Individual', 'Coalition Secondary Review',
    'Carrier Referral', 'Account Current Month End', 'Current Month End', 'Policy Status Indicator', 'Comments',
    'Insured Address Line 1', 'Insured Address Line 2', 'Insured City', 'Insured State', 'Insured Zip Code',
    'Revenue', 'Gross Profit / Net Revenue', 'Industry', 'GICS Code', 'Network and Information Security',
    'Regulatory Fines and Penalties', 'Multimedia Content', 'PCI Fines and Assessments', 'Breach Response',
    'Crisis Management and Public Relationship', 'Cyber Extortion', 'Business Interruption And Extra Expense',
    'Digital Asset Restoration', 'Funds Transfer Fraud', 'Reputation Repair', 'BI/PD - Third Party',
    'BI/PD - First Party', 'Pollution', 'Computer Replacement', 'Technology E&O', 'Service Fraud',
    'Reputational Harm Loss', 'Proof of Loss Preparation Expenses Sublimit', 'Invoice Manipulation Sublimit',
    'Phishing/Impersonation Repair', 'Funds Transfer Liability Sublimit', 'Criminal Reward Sublimit',
    'Court Attendance Sublimit', 'MPL Sublimit', 'Breach Response Costs Sublimit',
    'Systems Integrity Restoration', 'Enhanced Waiting Period (Y/N)', 'TCPA', 'Insurance Program', 'Market',
    'Retroactive Date', 'Renewal of Policy', 'Currency', 'Retroactive Short Date', 'Extended Reporting Period',
    'ERP Tail Date', 'Country', 'System Improvement Sublimit', 'Primary Carrier',
    'Business Interruption Sublimit', 'Excess Layer', 'AT Tax Amount', 'BE Tax Amount', 'BG Tax Amount',
    'CY Tax Amount', 'DE Tax Amount', 'DK Tax Amount', 'ES Tax Amount', 'FI Tax Amount', 'FR Tax Amount',
    'GR Tax Amount', 'HU Tax Amount', 'IE Tax Amount', 'IT Tax Amount', 'LU Tax Amount', 'MT Tax Amount',
    'NL Tax Amount', 'PT Tax Amount', 'SK Tax Amount',
)
SE_COLUMNS: tuple[str, ...] = (  # 92, AllianzSEAccountCurrentResults-September 2026.xlsx
    'Internal ID', 'External ID', 'Insured Name', 'Insured Primary URL', 'Policy Type', 'Module', 'Full Policy',
    'Coalition Policy Number', 'Policy Effective Date', 'Policy Expiration Date', 'Transaction Effective Date',
    'Transaction Type', 'Transaction Description', 'Transaction Effective (Bind) Date', 'Aggregate Total Limit',
    'Allianz Quota Share %', 'Allianz Limit of Liability', 'SIR / Attachment Point', 'Total Bound Premium',
    'Allianz Bound Premium', 'Coalition Commission %', 'Allianz Commission to Coalition', 'Allianz Net Premium',
    'Comments', 'Insured Address Line 1', 'Insured Address Line 2', 'Insured City', 'Insured State',
    'Insured Zip Code', 'Revenue', 'Gross Profit / Net Revenue', 'Industry', 'GICS Code',
    'Enhanced Waiting Period (Y/N)', 'TCPA', 'Insurance Program', 'Market', 'Renewal of Policy', 'Currency',
    'Retroactive Date', 'Retroactive Short Date', 'Extended Reporting Period', 'ERP Tail Date', 'Country',
    'Excess Layer', 'Network and Information Security', 'Regulatory Fines and Penalties', 'Multimedia Content',
    'PCI Fines and Assessments', 'Breach Response', 'Crisis Management and Public Relationship',
    'Cyber Extortion', 'Business Interruption And Extra Expense', 'Digital Asset Restoration',
    'Funds Transfer Fraud', 'Reputation Repair', 'BI/PD - Third Party', 'BI/PD - First Party', 'Pollution',
    'Computer Replacement', 'Technology E&O', 'Service Fraud', 'Reputational Harm Loss',
    'Proof of Loss Preparation Expenses', 'Invoice Manipulation Sublimit', 'Phising Sublimit',
    'Funds Transfer Liability Sublimit', 'Criminal Reward Sublimit', 'Court Attendance Sublimit',
    'MPL Sublimit', 'Breach Response Cost', 'Systems Integrity Restoration', 'AT Tax Amount', 'BE Tax Amount',
    'BG Tax Amount', 'CY Tax Amount', 'DE Tax Amount', 'DK Tax Amount', 'ES Tax Amount', 'FI Tax Amount',
    'FR Tax Amount', 'GR Tax Amount', 'HU Tax Amount', 'IE Tax Amount', 'IT Tax Amount', 'LU Tax Amount',
    'MT Tax Amount', 'System Improvement Sublimit', 'Business Interruption Sublimit', 'NL Tax Amount',
    'PT Tax Amount', 'SK Tax Amount',
)
UKB_COLUMNS: tuple[str, ...] = (  # 109, AllianzUKBranchofGmbHAccountCurrentResults-September 2026.xlsx
    'Internal ID', 'External ID', 'Insured Name', 'Insured Primary URL', 'Policy Type', 'Module', 'Full Policy',
    'Coalition Policy Number', 'Policy Effective Date', 'Policy Expiration Date', 'Transaction Effective Date',
    'Transaction Type', 'Transaction Description', 'Transaction Effective (Bind) Date', 'Aggregate Total Limit',
    'Total Limit', 'Allianz Quota Share %', 'Allianz Limit of Liability', 'SIR / Attachment Point',
    'Total Bound Premium', 'Allianz Bound Premium', 'Allianz Total Taxes & Levies', 'Total Earned Premium',
    'Total Unearned Premium', 'Coalition Commission %', 'Allianz Commission to Coalition',
    'Allianz Net Premium', 'Broker', 'Broker Address', 'Broker City', 'Broker State', 'Broker Zip Code',
    'Broker Reported License Number', 'Reported License Entity / Individual', 'Coalition Secondary Review',
    'Carrier Referral', 'Account Current Month End', 'Current Month End', 'Policy Status Indicator', 'Comments',
    'Insured Address Line 1', 'Insured Address Line 2', 'Insured City', 'Insured State', 'Insured Zip Code',
    'Revenue', 'Gross Profit / Net Revenue', 'Industry', 'GICS Code', 'Network and Information Security',
    'Regulatory Fines and Penalties', 'Multimedia Content', 'PCI Fines and Assessments', 'Breach Response',
    'Crisis Management and Public Relationship', 'Cyber Extortion', 'Business Interruption And Extra Expense',
    'Digital Asset Restoration', 'Funds Transfer Fraud', 'Reputation Repair', 'BI/PD - Third Party',
    'BI/PD - First Party', 'Pollution', 'Computer Replacement', 'Technology E&O', 'Service Fraud',
    'Reputational Harm Loss', 'Proof of Loss Preparation Expenses Sublimit', 'Invoice Manipulation Sublimit',
    'Phishing/Impersonation Repair', 'Funds Transfer Liability Sublimit', 'Criminal Reward Sublimit',
    'Court Attendance Sublimit', 'MPL Sublimit', 'Breach Response Costs Sublimit',
    'Systems Integrity Restoration', 'System Improvement Sublimit', 'Business Interruption Sublimit',
    'Enhanced Waiting Period (Y/N)', 'TCPA', 'Insurance Program', 'Market', 'Retroactive Date',
    'Renewal of Policy', 'Currency', 'Retroactive Short Date', 'Extended Reporting Period', 'ERP Tail Date',
    'Country', 'Primary Carrier', 'Excess Layer', 'AT Tax Amount', 'BE Tax Amount', 'BG Tax Amount',
    'CY Tax Amount', 'DE Tax Amount', 'DK Tax Amount', 'ES Tax Amount', 'FI Tax Amount', 'FR Tax Amount',
    'GR Tax Amount', 'HU Tax Amount', 'IE Tax Amount', 'IT Tax Amount', 'LU Tax Amount', 'MT Tax Amount',
    'NL Tax Amount', 'PT Tax Amount', 'SK Tax Amount',
)

HDI_CAN_COLUMNS: tuple[str, ...] = (  # 78, Coalition - HDI Australia (Canada Format) - September 2026 BDX Report.csv
    'Internal ID', 'External ID', 'Insured Name', 'Policy Type', 'Policy Number', 'Module', 'Full Policy',
    'Coalition Policy Number', 'Policy Effective Date', 'Policy Expiration Date', 'Transaction Effective Date',
    'Transaction Type', 'Transaction Description', 'Transaction Effective (Bind) Date', 'Aggregate Total Limit',
    'Total Limit', 'HDI Quota Share %', 'HDI Limit of Liability', 'SIR / Attachment Point', 'Total Bound Premium',
    'HDI Bound Premium', 'Coalition Commission %', 'HDI $ Commission to Coalition', 'HDI Net Premium',
    'Policy Status Indicator', 'Comments', 'Insured Address Line 1', 'Insured Address Line 2', 'Insured City',
    'Insured State', 'Insured Zip Code', 'Revenue', 'Gross Profit / Net Revenue', 'Industry', 'GICS Code',
    'Network and Information Security', 'Regulatory Fines and Penalties', 'Multimedia Content',
    'PCI Fines and Assessments', 'Breach Response', 'Breach Response Costs',
    'Crisis Management and Public Relationship', 'Cyber Extortion', 'Business Interruption And Extra Expense',
    'Enhanced Waiting Period (Y/N)', 'Digital Asset Restoration', 'Funds Transfer Fraud', 'Reputation Repair',
    'BI/PD - Third Party', 'BI/PD - First Party', 'Pollution', 'Systems Integrity Restoration',
    'Computer Replacement', 'Technology E&O', 'Service Fraud', 'TCPA', 'Primary Insurance',
    'Reputational Harm Loss', 'Insurance Program', 'Market', 'Retroactive Date', 'NJ Transaction Number',
    'Renewal of Policy', 'Currency', 'Retroactive Short Date', 'Extended Reporting Period', 'ERP Tail Date',
    'Primary Carrier', 'Schedule Rating Modification', 'Binder Edit', 'Excess Layer',
    'Court Attendance Sublimit', 'Criminal Reward Sublimit', 'Funds Transfer Liability Sublimit',
    'Invoice Manipulation Sublimit', 'MPL Sublimit', 'Phishing Sublimit', 'Proof of Loss Preparation Expenses',
)
HDI_CANADA_FORMAT_REPORT = "HDI AUS AC (Canada format)"
"""The NetSuite search the user is creating (Nov 2026) for the Australia population in the HDI Canada
layout. Not in the manifest until it exists; setup skips it until it is registered."""

AUS_UK_EXPORT_COLUMNS: tuple[str, ...] = tuple(
    "Phising Sublimit" if c == "Phishing Sublimit" else c for c in AUS_UK_COLUMNS
)
"""The UK-format NetSuite search's own columns (it spells it 'Phising')."""
AUS_UK_ADDR_FIELDS: tuple[str, ...] = tuple(
    dict.fromkeys(c for c in AUS_UK_EXPORT_COLUMNS + M.T.ADDRESS_FIELDS if c != KEY)
)
"""Every column the UK-format report's prep renames to ``Addr <name>``: MSIG's address fields plus
the rest of the search, so the UK-format files can be built from the same prepped data."""

EU_SHARED = ("allianz_intl_relabel", "allianz_eu_tax_columns")
EU_TAIL = ("allianz_intl_book", "allianz_eu_formats")


@dataclass(frozen=True)
class Country:
    key: str
    """CLI name (``--country``)"""
    report: str
    """pipeui report (source) name, as the manifest registers it"""
    sample: str
    """an export name the report's pattern claims (finds a renamed report)"""
    label: str
    """``Allianz <label>`` names the function set and the control file"""
    day: str
    """``Day 5`` / ``Day 10``: the Account Current/<month> folder it is sent from"""
    members: tuple[str, ...]
    """the function set, in order"""
    columns: tuple[str, ...]
    files: dict[str, str]
    """Book → pipeui file-name template"""
    sent_name: str
    """the single file sent before the split: strftime pattern + {M} (month number)"""
    sum_column: str = A.BOUND_PREMIUM
    looker: bool = True
    report_steps: bool = False
    """the joins and set run per output (the AUS UK format; see the module docstring)"""
    split_names: dict[str, str] = field(default_factory=dict)
    """Book → output name, when the file says something else (Australia: Non-LM / LM)"""
    carrier: str = "Allianz"
    """names the function set and control file (``<carrier> <label> BDX``)"""
    split: bool = True
    """the New Allianz Runoff / Sub1bn / 1bn+ split; HDI is one file (``files`` = {ALL: ...})"""
    file_format: str = "xlsx"

    @property
    def function_set(self) -> str:
        return f"{self.carrier} {self.label} BDX"

    @property
    def control_file(self) -> dict:
        return {
            "file_name": f"{self.carrier} {self.label} Control - {{YYYY-MM}}.csv", "sum_column": self.sum_column,
            "sum_label": self.sum_column, "label_prefix": f"{self.carrier} {self.label}",
        }

    def output_name(self, book: str) -> str:
        return self.split_names.get(book, book)

    @property
    def outputs(self) -> list[dict]:
        return [
            {
                "name": self.output_name(book), "file_name": template, "format": self.file_format,
                "filter_column": "Book" if self.split else None, "filter_value": book if self.split else None,
                "columns": list(self.columns),
            }
            for book, template in self.files.items()
        ]


def _eu_files(stem: str) -> dict[str, str]:
    return {book: f"Allianz_{stem}_AccountCurrentResults - {{M}}.{{YYYY}} - {book}.xlsx" for book in BOOKS}


BOOKS = (T.BOOK_RUNOFF, T.BOOK_SUB1BN, T.BOOK_1BN)
ALL = "All"
"""The one output of a report that isn't split (HDI)."""
AUS_NAMES = {T.BOOK_RUNOFF: "Runoff", T.BOOK_SUB1BN: "Non-LM", T.BOOK_1BN: "LM"}

COUNTRIES: dict[str, Country] = {c.key: c for c in (
    Country(
        "aus", "Allianz AUS AC", "AllianzAUSAccountCurrentResults268.csv", "AUS", "Day 5",
        ("allianz_aus_master_gate", "allianz_intl_relabel", "allianz_aus_gst_stamp_duty", "allianz_intl_book",
         "allianz_aus_formats"),
        AUS_COLUMNS,
        {b: f"AllianzAccount_Australia_CurrentResults - {{M}}.{{YYYY}} - All - {AUS_NAMES[b]}.xlsx" for b in BOOKS},
        "AllianzAUSAccountCurrentResults - %Y.{M} (AUS Format).csv",
        sum_column="Annual Gross Written Premium", looker=False, split_names=AUS_NAMES,
    ),
    Country(
        "aus-uk", "Allianz AUS AC (UK format)", "AllianzAUSAccountCurrentUKFormatResults630.csv",
        "AUS (UK Format)", "Day 5",
        ("allianz_aus_uk_master_gate", "allianz_intl_relabel", "allianz_eu_fill_limits",
         "allianz_blank_earned_premium", "allianz_intl_book", "allianz_aus_formats", "allianz_aus_uk_column_names"),
        AUS_UK_COLUMNS,
        {b: f"AllianzAccount_Australia_CurrentResults - {{M}}.{{YYYY}} - UK Format - {AUS_NAMES[b]}.xlsx"
         for b in BOOKS},
        "AllianzAUSAccountCurrentResults - %Y.{M} (UK Format).csv",
        looker=False, report_steps=True, split_names=AUS_NAMES,
    ),
    Country(
        "deu", "Allianz Germany AC", "AllianzGERAccountCurrentResults679.csv", "Germany", "Day 5",
        ("allianz_deu_master_gate",) + EU_SHARED
        + ("allianz_eu_fill_limits", "allianz_blank_earned_premium") + EU_TAIL,
        DE_COLUMNS, _eu_files("Germany"), "AllianzDEAccountCurrentResults-%B %Y.xlsx",
    ),
    Country(
        "dnk", "Allianz Denmark AC", "AllianzDenmarkAccountCurrentv2Results885.csv", "Denmark", "Day 5",
        ("allianz_dnk_master_gate",) + EU_SHARED
        + ("allianz_dnk_danish_tax", "allianz_eu_fill_limits", "allianz_blank_earned_premium") + EU_TAIL,
        DK_COLUMNS, _eu_files("Denmark"), "AllianzDenmarkAccountCurrentResults-%B %Y.xlsx",
    ),
    Country(
        "fra", "Allianz France AC", "AllianzFranceAccountCurrentResults316.csv", "France", "Day 10",
        ("allianz_fra_master_gate",) + EU_SHARED
        + ("allianz_fra_french_tax", "allianz_france_fill_limits", "allianz_blank_earned_premium") + EU_TAIL,
        FR_COLUMNS, _eu_files("France"), "AllianzFRAccountCurrentResults-%B %Y.xlsx",
    ),
    Country(
        "swe", "Allianz Sweden AC", "AllianzSwedenAccountCurrentResults147.csv", "Sweden", "Day 10",
        ("allianz_swe_master_gate",) + EU_SHARED + ("allianz_sweden_fill_limits",) + EU_TAIL,
        SE_COLUMNS, _eu_files("Sweden"), "AllianzSEAccountCurrentResults-%B %Y.xlsx",
    ),
    Country(
        "ukbranch", "Allianz UK Branch of GmbH AC", "AllianzUKBranchofGmbHAccountCurrentResults246.csv",
        "UK Branch of GmbH", "Day 10",
        ("allianz_ukbranch_master_gate",) + EU_SHARED
        + ("allianz_france_fill_limits", "allianz_blank_earned_premium") + EU_TAIL,
        UKB_COLUMNS,
        {b: f"Allianz_UKBranchofGmbH_AccountCurrentResults_{{M}}.{{YYYY}}_{b}.xlsx" for b in BOOKS},
        "AllianzUKBranchofGmbHAccountCurrentResults-%B %Y.xlsx",
    ),
    Country(
        "hdi-aus", "HDI AUS AC", "HDIAUSAccountCurrentResults589.csv", "AUS", "Day 10",
        ("hdi_aus_master_gate", "allianz_intl_relabel", "hdi_aus_gst_stamp_duty", "allianz_aus_formats"),
        AUS_COLUMNS, {ALL: "Coalition - HDI Australia - {Month} {YYYY} BDX Report.csv"},
        "Coalition - HDI Australia - %B %Y BDX Report.csv",
        sum_column="Base Premium Amount", looker=False, carrier="HDI", split=False, file_format="csv",
    ),
    Country(
        "hdi-aus-can", HDI_CANADA_FORMAT_REPORT, "", "AUS (Canada Format)", "Day 10",
        ("hdi_aus_master_gate", "allianz_intl_relabel", "hdi_can_fill_limits", "allianz_aus_formats"),
        HDI_CAN_COLUMNS, {ALL: "Coalition - HDI Australia (Canada Format) - {Month} {YYYY} BDX Report.csv"},
        "Coalition - HDI Australia (Canada Format) - %B %Y BDX Report.csv",
        sum_column="HDI Bound Premium", looker=False, carrier="HDI", split=False, file_format="csv",
    ),
)}

ADDR = T.UK_FORMAT_PREFIX
PREFIX_STEP = "allianz_intl_prefix"


def aus_uk_prep() -> dict[str, dict]:
    """The UK-format report's prep: every column renamed to ``Addr <name>`` (MSIG reads its address
    fields from these; the UK-format files read all of them)."""
    return M._prep(ADDR, AUS_UK_ADDR_FIELDS)


# ── pipeui setup ───────────────────────────────────────────────────────────────────────────────

def setup_pipeline(client, keys: tuple[str, ...] | None = None) -> list[str]:
    """Wires the countries' reports in pipeui (all of them by default); safe to re-run (only what's
    missing or different changes). Returns what was done."""
    done: list[str] = []
    countries = [COUNTRIES[k] for k in (keys or tuple(COUNTRIES))]
    client.scan_functions()
    names = tuple(dict.fromkeys([PREFIX_STEP] + [n for c in countries for n in c.members]))
    fn = A._function_ids(client, names, TRANSFORMS_FILE)
    sources = client.sources()
    master = A._report_for(sources, A.MASTER_REPORT, A.MASTER_SAMPLE)
    policylist = None
    if any(c.split for c in countries):
        policylist = A._report_for(sources, POLICYLIST_REPORT, POLICYLIST_SAMPLE)
        done += M._ensure_prep(client, policylist, POLICYLIST_PREP)
    looker = None
    if any(c.looker for c in countries):
        looker = A._report_for(sources, LOOKER_REPORT, LOOKER_SAMPLE)
        done += M._ensure_prep(client, looker, LOOKER_PREP)

    for country in countries:
        try:
            ac = A._report_for(sources, country.report, country.sample or None)
        except LookupError:
            done.append(f"{country.report}: skipped, no such pipeui report yet (register its NetSuite search first)")
            continue
        sid = ac["source_id"]
        key = f"{T.AC_PREFIX} {KEY}"
        joins = [(master, False, KEY)] \
            + ([(policylist, True, "PL Internal ID")] if country.split else []) \
            + ([(looker, True, f"{T.LOOKER_PREFIX} {T.LOOKER_KEY}")] if country.looker else [])
        if _set_members(client, country.function_set) not in (None, [fn[n] for n in country.members]):
            done.append(f"{country.function_set}: updated its functions")
        set_id = client.save_function_set(
            country.function_set, [fn[n] for n in country.members],
            f"Allianz {country.label} account current ({country.day}): the month's Master rows, otc's "
            f"formatting, and Book for the New Allianz split (Runoff before {T.RUNOFF_BEFORE:%m/%d/%Y}, "
            "then Sub1bn / 1bn+ by Arch Segment).",
        )
        if country.report_steps:
            done += M._ensure_prep(client, ac, aus_uk_prep())
            done += _save_outputs(client, sid, country)
            key = f"{ADDR} {KEY}"
            for output in client.outputs(sid)["outputs"]:
                done += _wire(client, output["output_id"], joins, key, set_id, country, output["name"])
        else:
            if A._ensure_function_step(client, sid, fn[PREFIX_STEP], PREFIX_STEP):
                done.append(f"{country.report}: attached {PREFIX_STEP}")
            done += _wire(client, sid, joins, key, set_id, country, country.report)
            pipeline_columns = {"columns": list(country.columns) + (["Book"] if country.split else []), "excluded": []}
            done += _ensure_select(client, sid, pipeline_columns, country.report)
            done += _save_outputs(client, sid, country)
    return done


def _wire(client, owner: str, joins: list, left_key: str, set_id: str, country: Country, label: str) -> list[str]:
    """Joins (left, on ``left_key``), then the country's set, on a report or one output."""
    done = []
    steps = client.pipeline(owner)
    joined = {s["builtin_config"]["right_source_id"]: s for s in steps if s.get("builtin_type") == "join"}
    for right, transformed, right_col in joins:
        config = {
            "right_source_id": right["source_id"], "join_type": "left", "use_transformed": transformed,
            "on": [{"left_col": left_key, "right_col": right_col}], "keep_columns": "all",
        }
        existing = joined.get(right["source_id"])
        if existing is not None:
            if {k: existing["builtin_config"].get(k) for k in config} != config:
                client.patch_builtin(owner, existing["step_id"], config)
                done.append(f"{label}: updated the {right['source_name']} join ({left_key} = {right_col})")
            continue
        client.attach_builtin(owner, "join", config)
        done.append(f"{label}: joined {right['source_name']} on {left_key} = {right_col}")
    if not any(s.get("set_id") == set_id for s in client.pipeline(owner)):
        client.attach_step(owner, set_id=set_id)
        done.append(f"{label}: attached set {country.function_set}")
    if _canonical_order(client, owner, set_id):
        done.append(f"{label}: put the steps in order (prefix, joins, {country.function_set}, filter, select)")
    return done


def _canonical_order(client, owner: str, set_id: str) -> bool:
    """The prefix step first, then the joins (they key on its ``AC Internal ID``), then the set,
    then the Book filter (an output's, which needs the set's ``Book``) and select_columns. pipeui
    places a step attached later below a function step it can't see through, so this fixes the order
    after any attach. Returns whether it changed."""
    steps = client.pipeline(owner)

    def rank(step: dict) -> int:
        if step.get("set_name") == PREFIX_STEP:
            return 0
        if step.get("builtin_type") == "join":
            return 1
        if step.get("set_id") == set_id:
            return 2
        if step.get("builtin_type") == "filter":
            return 3
        return 4

    order = sorted(steps, key=rank)  # stable: keeps the joins' (and the rest's) own order
    if order == steps:
        return False
    client.reorder(owner, [s.get("step_id") or s["source_function_map_id"] for s in order])
    return True


def _set_members(client, name: str) -> list[str] | None:
    """A function set's member ids in order, or None when there's no such set yet."""
    import requests

    existing = next((s for s in client.function_sets() if s["set_name"] == name), None)
    if existing is None:
        return None
    detail = requests.get(client._url(f"/function-sets/{existing['set_id']}"), timeout=30).json()
    return [m["function_id"] for m in sorted(detail.get("members", []), key=lambda m: m["position"])]


def _ensure_select(client, sid: str, config: dict, label: str) -> list[str]:
    existing = next((s for s in client.pipeline(sid) if s.get("builtin_type") == "select_columns"), None)
    if existing is None:
        client.attach_builtin(sid, "select_columns", config)
        return [f"{label}: attached select_columns"]
    if existing["builtin_config"].get("columns") != config["columns"]:
        client.patch_builtin(sid, existing["step_id"], config)
        return [f"{label}: updated select_columns"]
    return []


def _save_outputs(client, sid: str, country: Country) -> list[str]:
    current = client.outputs(sid)
    as_saved = [{k: o.get(k) for k in country.outputs[0]} for o in current["outputs"]]
    if as_saved != country.outputs or current.get("summary") != country.control_file:
        client.save_outputs(sid, country.outputs, country.control_file)
        return [f"{country.report}: saved {len(country.outputs)} outputs and the control file"]
    return []


# ── checks against what was sent ───────────────────────────────────────────────────────────────

def month_folder(account_current: Path, month: str) -> Path:
    return account_current / month


def split_files(account_current: Path, country: Country, month: str) -> dict[str, Path]:
    """Book → the month's sent split file (the New Allianz names), wherever it sits under the month.
    Names match case-insensitively: analysts save 'sub1bn' as often as 'Sub1bn'."""
    year, mm = month.split("-")
    on_drive: dict[str, list[Path]] = {}
    for path in month_folder(account_current, month).rglob("*.xlsx"):
        on_drive.setdefault(path.name.lower(), []).append(path)
    found = {}
    for book, template in country.files.items():
        name = template.replace("{M}", str(int(mm))).replace("{YYYY}", year)
        hits = sorted(on_drive.get(name.lower(), []))
        if hits:
            found[book] = hits[0]
    return found


def single_file(account_current: Path, country: Country, month: str) -> Path | None:
    """The single file sent before the split (otc's names), in the month's Day folder."""
    stamp = pd.Timestamp(f"{month}-01")
    name = stamp.strftime(country.sent_name).replace("{M}", str(stamp.month))
    path = month_folder(account_current, month) / country.day / name
    return path if path.exists() else None


def latest_export(downloads: Path, country: Country) -> Path:
    """The newest NetSuite export the country's report pattern claims (as pipeui would load it)."""
    from finance_tools.bdx_reports.manifest import BDX_REPORTS
    from finance_tools.bdx_reports.register import newest_matching_file

    spec = next((s for s in BDX_REPORTS if s.name == country.report), None)
    if spec is None:
        raise FileNotFoundError(f"{country.report} isn't in the BDX manifest yet")
    path = newest_matching_file(downloads, spec.pattern)
    if path is None:
        raise FileNotFoundError(f"No {country.report} export in {downloads}")
    return path


def read_master(path: Path) -> pd.DataFrame:
    """The Master sheet of a Cyber Masterfile (only the columns the gate and split read)."""
    wanted = {KEY, "Allianz Quota Share", "HDI Quota Share", "Policy Subsidiary", "Subsidiary [Agency Customer]",
              "Arch Segment"}
    return pd.read_excel(path, sheet_name="Master", usecols=lambda c: c in wanted)


def read_policylist_segments(path: Path) -> pd.DataFrame:
    """``PL Internal ID`` / ``PL Arch Segment`` from a PolicyList export (as the report's prep makes them)."""
    import duckdb

    return duckdb.connect().execute(
        'SELECT DISTINCT ON ("Internal ID") TRY_CAST("Internal ID" AS BIGINT) AS "PL Internal ID", '
        '"Arch Segment" AS "PL Arch Segment" FROM read_csv(?, all_varchar=true, header=true)', [str(path)],
    ).df()


def offline_books(export: pd.DataFrame, master: pd.DataFrame, segments: pd.DataFrame | None,
                  country: Country) -> pd.DataFrame:
    """``Internal ID`` / ``Book`` for the rows a month's Master gates in, computed in-process with the
    pipeline's own gate and split functions, joined the way pipeui joins them (the export prefixed,
    the Master raw). For checking past months without swapping the live Master."""
    import duckdb

    prefix = T.UK_FORMAT_PREFIX if country.report_steps else T.AC_PREFIX
    con = duckdb.connect()
    con.register("ac", export.rename(columns={c: f"{prefix} {c}" for c in export.columns}))
    con.register("m", master)
    sql = f'SELECT ac.*, m.* FROM ac LEFT JOIN m ON ac."{prefix} Internal ID" = m."Internal ID"'
    if segments is not None:
        con.register("pl", segments)
        sql = f'SELECT j.*, pl.* FROM ({sql}) j LEFT JOIN pl ON j."{prefix} Internal ID" = pl."PL Internal ID"'
    joined = con.execute(sql).df()
    gate = getattr(T, next(n for n in country.members if n.endswith("_master_gate")))
    out = T.allianz_intl_book(gate(joined))
    return out[[KEY, "Book", "Policy Effective Date", "Arch Segment"]]


def read_export(path: Path, country: Country) -> pd.DataFrame:
    """A NetSuite export with Internal ID as a number (the rest as text), as the gate needs it."""
    df = pd.read_csv(path, dtype=str, low_memory=False)
    df[KEY] = pd.to_numeric(df[KEY], errors="coerce").astype("Int64")
    return df


@dataclass
class TransactionParity:
    """The month's Internal IDs (and, for a split month, each Book's) against the sent files."""
    country: str
    month: str
    sent: dict[str, set[str]]
    built: dict[str, set[str]]
    no_segment: list[str]

    @property
    def matches(self) -> bool:
        return all(self.sent[k] == self.built.get(k, set()) for k in self.sent)

    def report(self) -> str:
        lines = [f"{self.country} {self.month}: {'MATCH' if self.matches else 'DIFFERS'}"]
        for key in self.sent:
            sent, built = self.sent[key], self.built.get(key, set())
            line = f"  {key}: built {len(built)}, sent {len(sent)}"
            if built - sent:
                line += f"; only built {sorted(built - sent)[:10]}"
            if sent - built:
                line += f"; only sent {sorted(sent - built)[:10]}"
            lines.append(line)
        if self.no_segment:
            lines.append(f"  new-paper rows with no Arch Segment (sent on Sub1bn): {self.no_segment[:10]}")
        return "\n".join(lines)


def _ids(df: pd.DataFrame) -> set[str]:
    return set(df[KEY].astype(str).str.replace(r"\.0$", "", regex=True))


def check_transactions(country: Country, month: str, master_path: Path, account_current: Path,
                       downloads: Path, policylist: Path | None = None) -> TransactionParity:
    """Gate the newest export with ``master_path`` (that month's Master) and compare the Internal IDs
    with what was sent: per Book against the split files when the month has them, else in total
    against the single file."""
    export = read_export(latest_export(downloads, country), country)
    master = read_master(master_path)
    segments = read_policylist_segments(policylist) if policylist else None
    books = offline_books(export, master, segments, country)
    split = split_files(account_current, country, month) if country.split else {}
    sent: dict[str, set[str]] = {}
    built: dict[str, set[str]] = {}
    if split:
        for book in BOOKS:
            name = country.output_name(book)
            sent[name] = _ids(A.read_deliverable(split[book])) if book in split else set()
            built[name] = _ids(books[books["Book"] == book])
    else:
        single = single_file(account_current, country, month)
        if single is None:
            raise FileNotFoundError(f"No sent {country.label} file for {month}")
        sent["all"] = _ids(A.read_deliverable(single))
        built["all"] = _ids(books)
    no_segment = books[(books["Book"] != T.BOOK_RUNOFF) & books["Arch Segment"].isna()] if country.split else books[:0]
    return TransactionParity(f"{country.carrier} {country.label}", month, sent, built, sorted(no_segment[KEY].astype(str)))


def _header_diff(built: list[str], sent: list[str]) -> list[str]:
    sent = [c for c in sent if not str(c).startswith("Unnamed:") and c != "Segment"]
    if built == sent:
        return []
    problems = []
    if set(built) != set(sent):
        problems.append(f"only built {[c for c in built if c not in sent]}, only sent {[c for c in sent if c not in built]}")
    else:
        problems.append("same columns, different order")
    return problems


def check_build(client, country: Country, month: str, account_current: Path) -> tuple[dict, list[str]]:
    """Builds the month in pipeui (the Build output files button) and compares it with what was sent:
    each split file with its sent split file, or all the books together with the single sent file.
    Returns (the build response, report lines)."""
    sid = A._report_for(client.sources(), country.report, country.sample)["source_id"]
    built = client.build_outputs(sid, month)
    paths = {f["name"]: Path(f["path"]) for f in built["files"] if f["name"] != "Control file"}
    lines = []
    split = split_files(account_current, country, month) if country.split else {}
    frames = {book: A.read_deliverable(paths[country.output_name(book)]) for book in country.files}
    for book, frame in frames.items():
        if list(frame.columns) != list(country.columns):
            lines.append(f"{country.output_name(book)}: built columns differ from the configured list")
    if split:
        for book in BOOKS:
            name = country.output_name(book)
            if book not in split:
                lines.append(f"{name}: no sent file; built {len(frames[book])} rows")
                continue
            sent = A.read_deliverable(split[book])
            lines += [f"{name}: header {p}" for p in _header_diff(list(frames[book].columns), list(sent.columns))]
            lines.append(A.parity_report([_compare(name, frames[book], sent)]))
        return built, lines
    single = single_file(account_current, country, month)
    if single is None:
        lines.append(f"No sent {country.label} file for {month} in {country.day}")
        return built, lines
    sent = A.read_deliverable(single)
    together = pd.concat(frames.values(), ignore_index=True)
    lines += [f"header {p}" for p in _header_diff(list(together.columns), list(sent.columns))]
    lines.append(A.parity_report([_compare(f"{country.label} ({single.name})", together, sent)]))
    return built, lines


def _compare(name: str, built: pd.DataFrame, sent: pd.DataFrame) -> A.BookParity:
    """``compare_book`` with the sent file's Phising/Phishing alias applied to both sides (the AUS
    UK format spells it 'Phishing' now), and the sent file's helper columns left out."""
    sent = sent[[c for c in sent.columns if not str(c).startswith("Unnamed:") and c != "Segment"]]
    built = built.rename(columns=A.HEADER_ALIASES)
    return A.compare_book(name, built, sent)


_MONTH = re.compile(r"^\d{4}-\d{2}$")


def master_for(account_current: Path, month: str) -> Path:
    """The month's Cyber Masterfile on Drive (Account Current/<YYYY-MM>/Masterfile-Cyber-<M>.<YYYY>-*.xlsx)."""
    if not _MONTH.match(month):
        raise ValueError(f"month must be YYYY-MM, got {month!r}")
    year, mm = month.split("-")
    hits = sorted((account_current / month).glob(f"Masterfile-Cyber-{int(mm)}.{year}-*.xlsx"))
    if not hits:
        raise FileNotFoundError(f"No Cyber Masterfile in {account_current / month}")
    return hits[-1]
