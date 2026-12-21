"""Allianz international account current files in pipeui (Day 5: Australia in both formats, Germany,
Denmark; Day 10: France, Sweden, UK Branch of GmbH), and HDI Australia (Day 10: AUS format and
Canada format, same Australia gate on HDI Quota Share, one file each, not split): the one-time
wiring, and checks of a build against the files that were sent.

Each country's NetSuite search (full history) is a pipeui report joined to the month's Master (raw),
the PolicyList (prepped to ``PL Internal ID`` / ``PL Insurance Program`` / ``PL Multi-National Policy``)
and, for the EU countries, Policy Query (Snowflake, prepped to ``PQ *``, joined on Coalition Policy
Number; the gate keeps the transaction's own row, else the policy's latest, and the taxes are scaled
to the premium). It replaced the Looker "Germany report for Allianz" on 2026-12-03. The EU reports
also run the ``allianz_sublimits_within_aggregate_limit`` check (``validations.py``). Its
function set (``pipeui_functions/allianz_intl/transforms.py``) gates the Master rows, ports otc's
formatting and sets ``Book``; the outputs write the "New Allianz" split (IIP1bn+ / Runoff / Sub1bn /
1bn+, the same names for every country; see ``allianz_intl_book``) and a control file
(Data → the report → Outputs → Build output files).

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

import dataclasses
import re
from dataclasses import dataclass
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
    "rename": {"renames": {KEY: "PL Internal ID", "Insurance Program": "PL Insurance Program",
                           "Multi-National Policy": "PL Multi-National Policy"}},
    "select_columns": {"columns": ["PL Internal ID", "PL Insurance Program", "PL Multi-National Policy"],
                       "excluded": []},
}
"""The PolicyList (749k rows) trimmed with SQL built-ins to the two columns the split falls back on
when the Master doesn't have them. Nothing else uses the PolicyList report."""

POLICY_QUERY_REPORT = "Policy Query"
POLICY_QUERY_SAMPLE = "Policy Query_2026-12-02-2016.csv"
_PQ_RENAMES = {
    **{src: f"{T.PQ_PREFIX} {dst}" for src, dst in T.PQ_FIELDS.items()},
    **{src: f"{T.PQ_PREFIX} {dst}" for src, dst in T.PQ_TAX_COLUMNS.items()},
    **{src: f"{T.PQ_PREFIX} {dst}" for src, dst in T.PQ_SUBLIMITS.items()},
}
POLICY_QUERY_PREP = {
    "rename": {"renames": _PQ_RENAMES},
    "select_columns": {"columns": list(_PQ_RENAMES.values()), "excluded": []},
}
"""Policy Query (~1.2 GB, 161 columns) trimmed with SQL built-ins to what the EU reports read: the
transaction / policy keys, PREMIUM, the 18 EU taxes and the two sublimits (a Python step on a frame
that size would hit pipeui's worker time limit). Lloyds ER reads the raw file, not this report."""
PQ_POLICY_KEY = f"{T.PQ_PREFIX} Coalition Policy Number"
RETIRED_REPORTS = ("Germany report for Allianz",)
"""Right-hand reports the EU reports used to join (the Looker, until 2026-12-03); setup removes those joins."""
VALIDATIONS_FILE = "pipeui_functions/allianz_intl/validations.py"
EU_CHECKS = ("allianz_sublimits_within_aggregate_limit",)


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

# ── the otc-only Day 10 carriers: each Oct 2026 send's columns, in order ─────────────────────────
HARTFORD_COLUMNS: tuple[str, ...] = (  # 79, HartFordUKAccountCurrentResults-October 2026 (Primary / Excess).xlsx
    'Internal ID', 'External ID', 'Insured Name', 'Insured Primary URL', 'Policy Type', 'Module', 'Full Policy',
    'Coalition Policy Number', 'Policy Effective Date', 'Policy Expiration Date', 'Transaction Effective Date',
    'Transaction Type', 'Transaction Description', 'Transaction Effective (Bind) Date', 'Aggregate Total Limit',
    'Hartford Quota Share %', 'Hartford Limit of Liability', 'SIR / Attachment Point', 'Total Bound Premium',
    'Hartford Bound Premium', 'Coalition Commission %', 'Hartford Commission to Coalition', 'Hartford Net Premium',
    'IPT', 'Coalition Secondary Review', 'Account Current Month End', 'Current Month End',
    'Policy Status Indicator', 'Comments', 'Insured Address Line 1', 'Insured Address Line 2', 'Insured City',
    'Insured State', 'Insured Zip Code', 'Revenue', 'Gross Profit / Net Revenue', 'Industry', 'GICS Code',
    'Enhanced Waiting Period (Y/N)', 'TCPA', 'Insurance Program', 'Market', 'Retroactive Date', 'Renewal of Policy',
    'Currency', 'Retroactive Short Date', 'Extended Reporting Period', 'ERP Tail Date', 'Country', 'Excess Layer',
    'Network and Information Security', 'Regulatory Fines and Penalties', 'Multimedia Content',
    'PCI Fines and Assessments', 'Breach Response', 'Crisis Management and Public Relationship', 'Cyber Extortion',
    'Business Interruption And Extra Expense', 'Digital Asset Restoration', 'Funds Transfer Fraud',
    'Reputation Repair', 'BI/PD - Third Party', 'BI/PD - First Party', 'Pollution', 'Computer Replacement',
    'Technology E&O', 'Service Fraud', 'Reputational Harm Loss', 'Proof of Loss Preparation Expenses',
    'Invoice Manipulation Sublimit', 'Phising Sublimit', 'Funds Transfer Liability Sublimit',
    'Criminal Reward Sublimit', 'Court Attendance Sublimit', 'MPL Sublimit', 'Breach Response Cost',
    'Systems Integrity Restoration', 'Date Created', 'Any One Claim',
)
HDI_CANADA_COLUMNS: tuple[str, ...] = (  # 92, HDICanadaAccountCurrent (HDI / Global SE) - 2026.10.xlsx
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
    'Primary Carrier', 'Schedule Rating Modification', 'Binder Edit', 'Excess Layer', 'Court Attendance Sublimit',
    'Criminal Reward Sublimit', 'Funds Transfer Liability Sublimit', 'Invoice Manipulation Sublimit',
    'MPL Sublimit', 'Phishing Sublimit', 'Proof of Loss Preparation Expenses',
    'Data Recovery and Computer Replacement Costs', 'Breach Response Separate Limit', 'DBI Security Failure',
    'DBI Voluntary Shutdown', 'DBI Systems Failure', 'Contingent Business Interruption (CBI)',
    'CBI Security Failure', 'CBI System Failure', 'CBI Voluntary Shutdown', 'CBI Non IT Security Failure',
    'CBI Non IT System Failure', 'Missed Bid', 'Enhanced Privacy', 'HDI Global SE',
)
CHAUCER_COLUMNS: tuple[str, ...] = (  # 107, ChaucerAccountCurrent-October 2026 (Post July 2024 / Post October 2025).xlsx
    'Internal ID', 'Transaction ID', 'Insured Name', 'Policy Type', 'Policy Number', 'Module', 'Full Policy',
    'Coalition Policy Number', 'Policy Effective Date', 'Policy Expiration Date', 'Transaction Effective Date',
    'Transaction Type', 'Transaction Description', 'Transaction Effective (Bind) Date', 'Aggregate Total Limit',
    'Total Limit', 'Chaucer %', 'Chaucer Limit of Liability', 'SIR', 'Total Gross Written Premium (GWP)',
    'Chaucer Bound Premium', 'Chaucer $ Commission to Coalition', 'Chaucer Net Premium', 'Total TRIA',
    'Chaucer TRIA', 'Tria Accepted (Yes / No)', 'Broker', 'Broker Address', 'Broker City', 'Broker State',
    'Broker Zip Code', 'Broker Commission %', 'Broker Reported License Number',
    'Reported License Entity / Individual', 'Coalition Secondary Review', 'Carrier Referral',
    'Account Current Month End', 'Current Month End', 'Policy Status Indicator', 'Comments',
    'Insured Address Line 1', 'Insured Address Line 2', 'Insured City', 'Insured State', 'Insured Zip Code',
    'Revenue', 'Gross Profit / Net Revenue', 'Industry', 'Network and Information Security',
    'Regulatory Fines and Penalties', 'Multimedia Content', 'PCI Fines and Assessments', 'Breach Response',
    'Breach Response Costs', 'Crisis Management and Public Relationship', 'Ransomware and Cyber Extortion',
    'Business Interruption And Extra Expense', 'Enhanced Waiting Period (Y/N)', 'Digital Asset Restoration',
    'Funds Transfer Fraud', 'Reputation Repair', 'BI/PD - Third Party', 'BI/PD - First Party', 'Pollution',
    'Systems Integrity Restoration', 'Computer Replacement', 'Technology E&O', 'Service Fraud', 'TCPA',
    'Primary Insurance', 'Reputational Harm Loss', 'Insurance Program', 'Market', 'Retroactive Date',
    'Schedule Rating Modification', 'NJ Transaction Number', 'Extended Reporting Period',
    'Proof of Loss Preparation Expenses', 'Invoice Manipulation Sublimit', 'Phising Sublimit',
    'Funds Transfer Liability Sublimit', 'Criminal Reward Sublimit', 'Court Attendance Sublimit', 'MPL Sublimit',
    'UMR', 'Excess Layer', 'Surplus 3.0', 'Breach Response Separate Limit', 'DBI Security Failure',
    'DBI Voluntary Shutdown', 'DBI Systems Failure', 'Contingent Business Interruption (CBI)',
    'CBI Security Failure', 'CBI System Failure', 'CBI Voluntary Shutdown', 'CBI Non IT Security Failure',
    'CBI Non IT System Failure', 'Missed Bid', 'Corrective Action Plan', 'Enhanced Privacy', 'Per Event Limit',
    'Non-IT Vendor CBI', 'Anyone Claim (Unlimited Reinstatements)', 'Run-Off', 'Run-Off Start Date',
    'Run-Off End Date', 'Data Recovery and Computer Replacement Costs',
)
MSIG_US_COLUMNS: tuple[str, ...] = (  # 93, Coalition - MSIG US - October 2026 BDX Report.xlsx
    'Internal ID', 'Internal ID.1', 'External ID', 'Insured Name', 'Policy Type', 'Coalition Policy Number',
    'Policy Effective Date', 'Policy Expiration Date', 'Transaction Effective Date', 'Date Created',
    'Transaction Type', 'Transaction Description', 'Aggregate Total Limit', 'SIR / Attachment Point',
    'MSIG Quota Share %', 'MSIG Limit of Liability', 'Total Bound Premium', 'MSIG Bound Premium',
    'Coalition Commission %', 'MSIG $ Commission To Coalition', 'MSIG Net Premium', 'Total TRIA', 'MSIG TRIA',
    'Tria Accepted (Yes / No)', 'Account Current Month End', 'Current Month End', 'Insured Address Line 1',
    'Insured Address Line 2', 'Insured City', 'Insured State', 'Insured Zip Code', 'Revenue', 'Industry',
    'GICS Code', 'Network and Information Security', 'Regulatory Fines and Penalties', 'Multimedia Content',
    'PCI Fines and Assessments', 'Breach Response', 'Crisis Management and Public Relationship', 'Cyber Extortion',
    'Business Interruption And Extra Expense', 'Digital Asset Restoration', 'Funds Transfer Fraud',
    'Reputation Repair', 'BI/PD - Third Party', 'BI/PD - First Party', 'Pollution', 'Computer Replacement',
    'Technology E&O', 'Service Fraud', 'Reputational Harm Loss', 'Enhanced Waiting Period (Y/N)', 'TCPA',
    'Insurance Program', 'Market', 'Retroactive Date', 'NJ Transaction Number', 'Renewal of Policy', 'Currency',
    'Retroactive Short Date', 'Extended Reporting Period', 'ERP Tail Date', 'Country', 'Excess Layer',
    'Soft Delete', 'Binder Edit/Soft Delete Complete', 'Proof of Loss Preparation Expenses',
    'Invoice Manipulation Sublimit', 'Phising Sublimit', 'Funds Transfer Liability Sublimit',
    'Criminal Reward Sublimit', 'Court Attendance Sublimit', 'Breach Response Cost', 'MPL Sublimit',
    'Systems Integrity Restoration', 'Surplus 3.0', 'Breach Response Separate Limit', 'DBI Security Failure',
    'DBI Voluntary Shutdown', 'DBI Systems Failure', 'Contingent Business Interruption (CBI)',
    'CBI Security Failure', 'CBI System Failure', 'CBI Voluntary Shutdown', 'CBI Non IT Security Failure',
    'Missed Bid', 'Corrective Action Plan', 'Enhanced Privacy', 'Per Event Limit',
    'Anyone Claim (Unlimited Reinstatements)', 'CBI Non IT System Failure',
    'Data Recovery and Computer Replacement Costs',
)
FORTEGRA_COLUMNS: tuple[str, ...] = (  # 169, FortegraAccountCurrent - October - 2026.10.xlsx
    'Internal ID', 'Transaction ID', 'Insured Name', 'Policy Type', 'FSICProgram', 'FSICClientID', 'LOB Code',
    'Policy Number', 'Module', 'Full Policy', 'Coalition Policy Number', 'Policy Effective Date',
    'Policy Expiration Date', 'Transaction Effective Date', 'Date Created', 'Transaction Type',
    'Transaction Description', 'Transaction Effective (Bind) Date', 'Total Limit', 'Fortegra %',
    'Fortegra Limit of Liability', 'SIR', 'Total Bound Premium', 'Fortegra Bound Premium', 'Fortegra Net Premium',
    'Fortegra Bound Premium Less TRIA', 'Coalition Commission%', 'Coalition Commission $', 'Total TRIA',
    'Fortegra TRIA Premium', 'Tria Accepted (Yes / No)', 'Broker', 'Broker Address', 'Broker City', 'Broker State',
    'Broker Zip Code', 'Reported License Entity / Individual', 'Coalition Secondary Review', 'Carrier Referral',
    'Account Current Month End', 'Current Month End', 'Policy Status Indicator', 'Comments',
    'Insured Address Line 1', 'Insured Address Line 2', 'Insured City', 'Insured State', 'Insured Zip Code',
    'Revenue', 'Gross Profit / Net Revenue', 'Industry', 'Network and Information Security',
    'Regulatory Fines and Penalties', 'Multimedia Content', 'PCI Fines and Assessments', 'Breach Response',
    'Breach Response Costs', 'Crisis Management and Public Relationship', 'Ransomware and Cyber Extortion',
    'Business Interruption And Extra Expense', 'Enhanced Waiting Period (Y/N)', 'Digital Asset Restoration',
    'Funds Transfer Fraud', 'Reputation Repair', 'BI/PD - Third Party', 'BI/PD - First Party', 'Pollution',
    'Systems Integrity Restoration', 'Computer Replacement', 'Technology E&O', 'Service Fraud', 'TCPA',
    'Primary Insurance', 'Reputational Harm Loss', 'Insurance Program', 'Market', 'Retroactive Date',
    'Surplus Lines Tax', 'Schedule Rating Modification', 'NJ Transaction Number', 'Extended Reporting Period',
    'ERP Tail Date', 'Surplus Lines Fees', 'Surplus Lines Tax.1', 'BOR License', 'BOR License Type',
    'BOR License Entity', 'MPL Total Limit 100%', 'Excess Layer', 'Soft Delete', 'Court Attendance Sublimit',
    'Criminal Reward Sublimit', 'Funds Transfer Liability Sublimit', 'Invoice Manipulation Sublimit',
    'Phishing/Impersonation Repair', 'Proof of Loss Preparation Expenses Sublimit', 'Surplus 3.0',
    'Breach Response Separate Limit', 'DBI Security Failure', 'DBI Voluntary Shutdown', 'DBI Systems Failure',
    'Contingent Business Interruption (CBI)', 'CBI Security Failure', 'CBI System Failure',
    'CBI Voluntary Shutdown', 'CBI Non IT Security Failure', 'CBI Non IT System Failure', 'Missed Bid',
    'Corrective Action Plan', 'Enhanced Privacy', 'Per Event Limit', 'Non-IT Vendor CBI',
    'Anyone Claim (Unlimited Reinstatements)', 'Run-Off', 'Run-Off Start Date', 'Run-Off End Date',
    'Data Recovery and Computer Replacement Costs', 'Fortegra MPL %', 'Fortegra MPL Limit', 'Total MPL Premium',
    'Fortegra Bound MPL Premium', 'Fortegra Net MPL Premium', 'Fortegra Cyber %', 'Total Cyber Premium',
    'Fortegra Bound Cyber Premium Less TRIA', 'Fortegra Net Cyber Premium',
    'Fortegra Network and Information Security', 'Fortegra Regulatory Fines and Penalties',
    'Fortegra Multimedia Content', 'Fortegra PCI Fines and Assessments', 'Fortegra Breach Response',
    'Fortegra Breach Response Costs', 'Fortegra Crisis Management and Public Relationship',
    'Fortegra Ransomware and Cyber Extortion', 'Fortegra Business Interruption And Extra Expense',
    'Fortegra Digital Asset Restoration', 'Fortegra Funds Transfer Fraud', 'Fortegra Reputation Repair',
    'Fortegra BI/PD - Third Party', 'Fortegra BI/PD - First Party', 'Fortegra Pollution',
    'Fortegra Systems Integrity Restoration', 'Fortegra Computer Replacement', 'Fortegra Technology E&O',
    'Fortegra Service Fraud', 'Fortegra Court Attendance Sublimit', 'Fortegra Criminal Reward Sublimit',
    'Fortegra Funds Transfer Liability Sublimit', 'Fortegra Invoice Manipulation Sublimit',
    'Fortegra Phishing/Impersonation Repair', 'Fortegra Proof of Loss Preparation Expenses Sublimit',
    'Fortegra Reputational Harm Loss', 'Fortegra Total Limit', 'Fortegra SIR',
    'Fortegra Breach Response Separate Limit', 'Fortegra DBI Security Failure', 'Fortegra DBI Voluntary Shutdown',
    'Fortegra DBI Systems Failure', 'Fortegra Contingent Business Interruption (CBI)',
    'Fortegra CBI Security Failure', 'Fortegra CBI System Failure', 'Fortegra CBI Voluntary Shutdown',
    'Fortegra CBI Non IT Security Failure', 'Fortegra CBI Non IT System Failure', 'Fortegra Missed Bid',
    'Fortegra Corrective Action Plan', 'Fortegra Enhanced Privacy', 'Fortegra Per Event Limit',
    'Fortegra Data Recovery and Computer Replacement Costs',
)
MSIG_US_NY_COLUMNS: tuple[str, ...] = tuple(c for c in MSIG_US_COLUMNS if c != "Internal ID.1")
ZURICH_PREMIUM_COLUMNS: tuple[str, ...] = (  # 93, ZurichPremiumDataFileResults102026 (internal).xlsx, Premium sheet
    'Internal ID', 'Netsuite Transaction ID', 'Policy Issued Date Date', 'Transaction Creation Date Date',
    'Transaction ID', 'Transaction Number', 'Zurich Company Number', 'Policy Type', 'Policy Number', 'Module',
    'Products', 'Total Price', 'Direct Commission', 'Transaction Description', 'Zurich Customer Id',
    'Insured Name [Customer Name]', 'Insured Address Line 1', 'Insured City', 'Insured State',
    'Insured Zip Code', 'Producer Code', 'Industry NAICS', 'Prepaid Indicator', 'Zurich Excess/Composit Code',
    'Policy Effective Date', 'Policy Expiration Date', 'Transaction Effective Date',
    'Transaction Expiration Date', 'Coverage Effective Date', 'Endorsement Reason', 'Cancellation Reason',
    'Previous Policy Number', 'High Limit', 'FTZ Indicator', 'FTZ Class', 'Reported License Type',
    'Reported License Number', 'Reported License Entity / Individual', 'NJ Transaction Number',
    'Surcharge Total', 'Admin Fee', 'Kentucky Insurance Surcharge', 'Kentucky Municipal Tax',
    'Kentucky Collection Fee', 'Prop Liab Ins Guaranty Assn Surcharge (PLIGA)',
    'Virgina Birth-Related Neurological Injury Surcharge', 'Washington Regulatory Surcharge',
    'West Virgina Surcharge', 'FL482', 'FL582', 'Premium (DO)', 'Exposure (DO)', 'Coinsurance Percentage (DO)',
    'Limit ID (DO)', 'Claims Made Date (DO)', 'Retroactive Date (DO)', 'Tail Expiration Date (DO)',
    'Occurrence Limit (DO)', 'BI Retention (DO)', 'Premium (EPL)', 'Exposure (EPL)',
    'Coinsurance Percentage (EPL)', 'Limit ID (EPL)', 'Claims Made Date (EPL)', 'Retroactive Date (EPL)',
    'Tail Expiration Date (EPL)', 'Occurrence Limit (EPL)', 'BI Retention (EPL)', 'Premium (FID)',
    'Exposure (FID)', 'Coinsurance Percentage (FID)', 'Limit ID (FID)', 'Claims Made Date (FID)',
    'Retroactive Date (FID)', 'Tail Expiration Date (FID)', 'Occurrence Limit (FID)', 'Premium (EXC)',
    'Exposure (EXC)', 'Limit ID (EXC)', 'Claims Made Date (EXC)', 'Retroactive Date (EXC)',
    'Tail Expiration Date (EXC)', 'Occurrence Limit (EXC)', 'Bodily Injury Deductible (EXC)', 'Premium (CM)',
    'Exposure (CM)', 'Location Count', 'Crime Ratable Employees', 'Ratable Employee Count', 'Crime Class Code',
    'Corporate Structure', 'Additional Defense Limit', 'FL682',
)
ZURICH_LOOKER_INTERNAL = ("Policy Issued Date Date", "Transaction Creation Date Date", "Transaction ID")
"""What the carrier's copy leaves out ("need to remove first 3 columns before sending to carrier"): the two
Looker dates and Looker's own Transaction ID; NetSuite's transaction ID goes out as 'Transaction ID'
(``ZURICH_CARRIER_RENAMES``), where the internal copy calls it 'Netsuite Transaction ID'."""
ZURICH_CARRIER_RENAMES_MAP = {"Netsuite Transaction ID": "Transaction ID"}
ZURICH_LOOKER_TRANSACTION_ID = "Looker Transaction ID"
"""Looker's own Transaction ID, renamed out of the way in the carrier copy (and not selected)."""
ZURICH_PREMIUM_EXTERNAL_COLUMNS = tuple(ZURICH_CARRIER_RENAMES_MAP.get(c, c) for c in ZURICH_PREMIUM_COLUMNS
                                        if c not in ZURICH_LOOKER_INTERNAL)
ZURICH_CRIME_COLUMNS: tuple[str, ...] = (  # 10, ZurichPremiumDataFileResults102026 (internal).xlsx, Crime sheet
    'Internal ID', 'Netsuite Transaction ID', 'Transaction Creation Date Date', 'Policy Issued Date Date',
    'Transaction ID', 'Transaction Number', 'Form Code', 'Exposure', 'Premium', 'Deductible',
)
ZURICH_CRIME_EXTERNAL_COLUMNS = tuple(ZURICH_CARRIER_RENAMES_MAP.get(c, c) for c in ZURICH_CRIME_COLUMNS
                                      if c not in ZURICH_LOOKER_INTERNAL)
"""The NY (Transverse) file: the main file's columns without NetSuite's repeated Internal ID."""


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
UK_EXPORT_COLUMNS = (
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
    'Invoice Manipulation Sublimit', 'Phising Sublimit', 'Funds Transfer Liability Sublimit',
    'Criminal Reward Sublimit', 'Court Attendance Sublimit', 'MPL Sublimit', 'Breach Response Cost',
    'Systems Integrity Restoration',
)
"""Search 6548's 88 columns (Nov / Dec 2026 exports)."""
UK_COLUMNS = UK_EXPORT_COLUMNS + T.UK_STM_FIELDS + (T.UK_CLASSIFICATION,)
"""The Oct 2026 Allianz UK send (all four split files): the search, the STM Surplus 3.0 columns, the
classification; 110 columns. otc's leading 'index' and the Looker's 'Unnamed: 0' weren't sent."""

UK_LIMITS_REPORT = "STM Limits Report"
UK_LIMITS_SAMPLE = "DataQualityLimitsSTMResults904.csv"
UK_LIMITS_PREP = M._prep(T.UK_LIMITS_PREFIX, T.UK_STM_FIELDS)
"""The STM Limits report trimmed with SQL built-ins to ``Lim Internal ID`` + the 21 columns Allianz UK
reads. Allianz US, MSIG AUS and Vantage join it raw, so its prepped output is the UK's alone."""
CUSTOMER_TYPE_REPORT = "Allianz UK Customer Type"
CUSTOMER_TYPE_SAMPLE = "Allianz UK Customer Type 2026-12-03.csv"
CUSTOMER_TYPE_FILE = "Allianz UK Customer Type {date}.csv"
CUSTOMER_TYPE_LOOKER = "Allianz UK - Customer Type *.csv"
CUSTOMER_TYPE_KEY = f"{T.UK_CUSTOMER_PREFIX} Transaction ID"
ZURICH_CRIME_LOOKER = "Exec Risks Zurich Crime Premium Report*.xlsx"
ZURICH_CRIME_FILE = "Zurich Crime Premium {date}.csv"


def zurich_crime_list(path: Path) -> pd.DataFrame:
    """The Looker 'Exec Risks Zurich Crime Premium Report' (look 3063) with a key pipeui can use: its
    NetSuite transaction ID repeats once per coverage line, and DuckDB drops the export's unnamed
    row-number column, so that number goes out as ``Crime Row``, first. The headers get otc's names
    (``ZURICH_LOOKER_RENAMES``); the dates stay dates."""
    raw = pd.read_excel(path)
    first = raw.columns[0]
    if not str(first).startswith("Unnamed"):
        raise ValueError(f"{path.name}: expected Looker's unnamed row-number column first, found {first!r}")
    out = raw.rename(columns={first: T.CRIME_ROW, **T.ZURICH_LOOKER_RENAMES})
    out[T.CRIME_ROW] = pd.to_numeric(out[T.CRIME_ROW], errors="raise").astype("int64")
    if out[T.CRIME_ROW].duplicated().any():
        raise ValueError(f"{path.name}: Looker's row numbers repeat")
    return out


def customer_type_list(path: Path) -> pd.DataFrame:
    """The Looker 'Allianz UK - Customer Type' export (look 5270, ~0.5M rows, mostly unclassified, with
    thousands of blank Transaction IDs pipeui can't key on) cut to the classified transactions:
    ``CT Transaction ID`` / ``CT Uk Company Classification``, one row per ID. Everything else goes
    out 'Other' (``allianz_uk_joined_columns``), so it needn't be loaded."""
    raw = pd.read_csv(path, dtype=str, usecols=lambda c: c in ("Transaction ID", T.UK_CLASSIFICATION))
    ids = raw["Transaction ID"].str.strip()
    classes = raw[T.UK_CLASSIFICATION].str.strip()
    keep = ids.notna() & (ids != "") & classes.notna() & (classes != "")
    out = pd.DataFrame({CUSTOMER_TYPE_KEY: ids[keep], f"{T.UK_CUSTOMER_PREFIX} {T.UK_CLASSIFICATION}": classes[keep]})
    return out.drop_duplicates(CUSTOMER_TYPE_KEY).sort_values(CUSTOMER_TYPE_KEY).reset_index(drop=True)


@dataclass(frozen=True)
class ExtraJoin:
    """A right-hand report one country joins besides the Master / PolicyList / Policy Query."""
    report: str
    sample: str
    prep: dict | None
    """the report's SQL prep (``_ensure_prep``), or None when the file arrives prefixed"""
    right_col: str
    left_col: str
    """on the prefixed Account Current (``AC <name>``)"""
    transformed: bool | None = None
    """join the report's transformed output; by default, when it has a ``prep``"""


STM_LIMITS_JOIN = ExtraJoin(
    UK_LIMITS_REPORT, UK_LIMITS_SAMPLE, UK_LIMITS_PREP, f"{T.UK_LIMITS_PREFIX} {KEY}", f"{T.AC_PREFIX} {KEY}",
)
"""STM Limits (the Surplus 3.0 columns, ``Lim <name>``) on Internal ID: Allianz UK, Chaucer, Fortegra, MSIG US."""
UK_JOINS = (
    STM_LIMITS_JOIN,
    ExtraJoin(CUSTOMER_TYPE_REPORT, CUSTOMER_TYPE_SAMPLE, None, CUSTOMER_TYPE_KEY, f"{T.AC_PREFIX} External ID"),
)
ZURICH_INTERNAL, ZURICH_EXTERNAL = "Internal", "External"
ZURICH_CARRIER_RENAMES = {ZURICH_EXTERNAL: {"Transaction ID": ZURICH_LOOKER_TRANSACTION_ID, **ZURICH_CARRIER_RENAMES_MAP}}
"""Zurich's two copies of each file: ours (internal) and the carrier's, without the Looker's first columns."""
MPL_MASTER = ("MPL Master", "Masterfile-MPL-10.2026-2026-11-01.xlsx")
"""Zurich gates on the MPL Masterfile (its Zurich Quota Share), not the Cyber one."""
ZURICH_PREMIUM_SAMPLE = (
    "Exec Risks Zurich Premium Report (need to remove first 3 columns before sending to carrier) 2026-11-06T1732.xlsx")
ZURICH_TXN_JOIN = ExtraJoin(
    "STM Transaction Report", "DataQualityDailyTransactionCheckAllTransactionsSTMResults0.csv",
    M.PREPS["STM Transaction Report"], f"{T.TXN_PREFIX} Transaction ID", f"{T.AC_PREFIX} Netsuite Transaction Id",
)
"""Zurich's Looker reports have no Internal ID: the STM Transaction Report (``Txn *``, the prep MSIG AUS
also uses) gives it, on the NetSuite transaction ID."""

MPL_JOIN = ExtraJoin(
    "MPL - Premium Breakdown", "MPL - Premium Breakdown 2026-11-04T1109.csv", None,
    f"{T.MPL_PREFIX} Policy Number", f"{T.AC_PREFIX} Coalition Policy Number", transformed=True,
)
"""Fortegra's MPL premium: the breakdown as Allianz US's ``mpl_premium_by_policy`` shapes it (one row per policy)."""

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
    sent_name: str | tuple[str, ...]
    """the single file sent before the split: strftime pattern + {M} (month number); Allianz UK sent two
    (Primary and Excess)"""
    sum_column: str = A.BOUND_PREMIUM
    policy_query: bool = True
    """joins Policy Query for the EU taxes and sublimits (and runs ``EU_CHECKS``)"""
    report_steps: bool = False
    """the joins and set run per output (the AUS UK format; see the module docstring)"""
    carrier: str = "Allianz"
    """names the function set and control file (``<carrier> <label> BDX``)"""
    split: bool = True
    """the New Allianz Runoff / Sub1bn / 1bn+ split (and its PolicyList join); HDI AUS is one file
    (``files`` = {ALL: ...}); the otc Day 10 carriers split on their own ``Book`` (see ``filtered``)"""
    file_format: str = "xlsx"
    extra_joins: tuple[ExtraJoin, ...] = ()
    """right-hand reports this country also joins (Allianz UK: STM Limits, Customer Type)"""
    file_columns: dict[str, tuple[str, ...]] | None = None
    """Book → that file's own columns, where one differs from ``columns`` (MSIG US's NY file)"""
    master_report: tuple[str, str] | None = None
    """(report, sample) of the Master it gates on, when not the Cyber Master (Zurich: the MPL Master)"""
    master_columns: str | None = None
    """For a search too big to prefix in Python (Fortegra, 288k rows): no prefix step; it joins the
    Master's transformed output (``Master <name>``) and a SQL filter keeps rows where this
    ``Master <carrier> Quota Share`` is > 0, before its set runs."""
    id_join: ExtraJoin | None = None
    """A file without Internal ID (Zurich's Looker reports): this join, made before the Master's, brings
    it (``master_left``), and the Master joins on that."""
    master_left: str | None = None
    """the left column of the Master join, when not ``AC Internal ID``"""
    copies: bool = False
    """its files are copies of every row (Zurich's internal / external), each with its own columns
    (``file_columns``), not a split on ``Book``"""
    file_renames: dict[str, dict[str, str]] | None = None
    """file → {a column of the build: its header in that file}: a rename step on that output, which
    pipeui runs before the output's select_columns (so ``file_columns`` names the renamed columns).
    Zurich's carrier copies put the NetSuite transaction ID under 'Transaction ID'."""
    sent_files: dict[str, tuple[str, str | None]] | None = None
    """file → (the sent workbook's name, with pipeui's tokens; its sheet, or None for the first), where
    each file is checked against its own sent copy (Zurich's Premium and Crime sheets)"""

    @property
    def filtered(self) -> bool:
        """Its outputs filter on ``Book``: more than one file, unless they're copies."""
        return len(self.files) > 1 and not self.copies

    def build_columns(self, book: str) -> list[str]:
        """The columns a file selects (after its ``file_renames``)."""
        return list((self.file_columns or {}).get(book, self.columns))

    @property
    def books(self) -> tuple[str, ...]:
        """The ``Book`` values its outputs filter on (Allianz UK: 'Primary - Runoff' … 'Excess - IIP1bn+')."""
        return tuple(self.files)

    @property
    def function_set(self) -> str:
        return f"{self.carrier} {self.label} BDX"

    @property
    def control_file(self) -> dict:
        return {
            "file_name": f"{self.carrier} {self.label} Control - {{YYYY-MM}}.csv", "sum_column": self.sum_column,
            "sum_label": self.sum_column, "label_prefix": f"{self.carrier} {self.label}",
        }

    @property
    def outputs(self) -> list[dict]:
        return [
            {
                "name": book, "file_name": template, "format": self.file_format,
                "filter_column": "Book" if self.filtered else None, "filter_value": book if self.filtered else None,
                "columns": self.build_columns(book),
            }
            for book, template in self.files.items()
        ]


def _eu_files(stem: str) -> dict[str, str]:
    return {book: f"Allianz_{stem}_AccountCurrentResults - {{M}}.{{YYYY}} - {book}.xlsx" for book in BOOKS}


BOOKS = (T.BOOK_RUNOFF, T.BOOK_SUB1BN, T.BOOK_1BN, T.BOOK_MN)
ALL = "All"
"""The one output of a report that isn't split (HDI)."""
UK_BOOKS = tuple(f"{layer} - {book}" for layer in (T.UK_PRIMARY, T.UK_EXCESS) for book in BOOKS)
"""Allianz UK's eight files: Primary / Excess (Excess Layer > 0) × the New Allianz books."""

COUNTRIES: dict[str, Country] = {c.key: c for c in (
    Country(
        "aus", "Allianz AUS AC", "AllianzAUSAccountCurrentResults268.csv", "AUS", "Day 5",
        ("allianz_aus_master_gate", "allianz_intl_relabel", "allianz_aus_gst_stamp_duty", "allianz_intl_book",
         "allianz_aus_formats"),
        AUS_COLUMNS,
        {b: f"AllianzAccount_Australia_CurrentResults - {{M}}.{{YYYY}} - All - {b}.xlsx" for b in BOOKS},
        "AllianzAUSAccountCurrentResults - %Y.{M} (AUS Format).csv",
        sum_column="Annual Gross Written Premium", policy_query=False,
    ),
    Country(
        "aus-uk", "Allianz AUS AC (UK format)", "AllianzAUSAccountCurrentUKFormatResults630.csv",
        "AUS (UK Format)", "Day 5",
        ("allianz_aus_uk_master_gate", "allianz_intl_relabel", "allianz_eu_fill_limits",
         "allianz_blank_earned_premium", "allianz_intl_book", "allianz_aus_formats", "allianz_aus_uk_column_names"),
        AUS_UK_COLUMNS,
        {b: f"AllianzAccount_Australia_CurrentResults - {{M}}.{{YYYY}} - UK Format - {b}.xlsx"
         for b in BOOKS},
        "AllianzAUSAccountCurrentResults - %Y.{M} (UK Format).csv",
        policy_query=False, report_steps=True,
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
        "uk", "Allianz UK AC", "AllianzUKAccountCurrentResults373.csv", "UK", "Day 5",
        ("allianz_uk_master_gate", "allianz_intl_relabel", "allianz_uk_joined_columns", "allianz_uk_fill_limits",
         "allianz_intl_book", "allianz_uk_layer_book", "allianz_uk_formats"),
        UK_COLUMNS, {b: f"Allianz_UK_AccountCurrentResults - {{M}}.{{YYYY}} - {b}.xlsx" for b in UK_BOOKS},
        ("AllianzAccountUKCurrentResults - {M}.%Y - Primary.xlsx", "AllianzAccountUKCurrentResults - {M}.%Y - Excess.xlsx"),
        policy_query=False, extra_joins=UK_JOINS,
    ),
    Country(
        "hdi-aus", "HDI AUS AC", "HDIAUSAccountCurrentResults589.csv", "AUS", "Day 10",
        ("hdi_aus_master_gate", "allianz_intl_relabel", "hdi_aus_gst_stamp_duty", "allianz_aus_formats"),
        AUS_COLUMNS, {ALL: "Coalition - HDI Australia - {Month} {YYYY} BDX Report.xlsx"},
        "Coalition - HDI Australia - %B %Y BDX Report.xlsx",  # sent as xlsx (Oct and Nov 2026)
        sum_column="Base Premium Amount", policy_query=False, carrier="HDI", split=False,
    ),
    Country(
        "hdi-aus-can", HDI_CANADA_FORMAT_REPORT, "", "AUS (Canada Format)", "Day 10",
        ("hdi_aus_master_gate", "allianz_intl_relabel", "hdi_can_fill_limits", "allianz_aus_formats"),
        HDI_CAN_COLUMNS, {ALL: "Coalition - HDI Australia (Canada Format) - {Month} {YYYY} BDX Report.csv"},
        "Coalition - HDI Australia (Canada Format) - %B %Y BDX Report.csv",
        sum_column="HDI Bound Premium", policy_query=False, carrier="HDI", split=False, file_format="csv",
    ),
    # ── otc's other Day 10 carriers (HartfordUKBDX, HDICanadaBDX, ChaucerBDX, MSIGUSBDX, FortegraBDX) ──
    Country(
        "hartford", "Hartford UK AC", "HartfordUKAccountCurrentResults593.csv", "UK", "Day 10",
        ("hartford_master_gate", "allianz_intl_relabel", "hartford_fill_limits", "hartford_layer_book",
         "carrier_ac_formats"),
        HARTFORD_COLUMNS,
        {b: f"HartFordUKAccountCurrentResults-{{Month}} {{YYYY}} ({b}).xlsx" for b in (T.HARTFORD_PRIMARY, T.HARTFORD_EXCESS)},
        "HartFordUKAccountCurrentResults-%B %Y.xlsx",
        sum_column="Hartford Bound Premium", policy_query=False, carrier="Hartford", split=False,
    ),
    Country(
        "hdi-can", "HDI Canada AC", "HDICanadaResults570.csv", "Canada", "Day 10",
        ("hdi_can_master_gate", "allianz_intl_relabel", "hdi_can_fill_limits", "hdi_can_global_se_book",
         "carrier_ac_formats"),
        HDI_CANADA_COLUMNS,
        {b: f"HDICanadaAccountCurrent ({b}) - {{YYYY}}.{{MM}}.xlsx" for b in (T.HDI_BOOK, T.HDI_GLOBAL_SE_BOOK)},
        "HDICanadaAccountCurrent - %Y.%m.xlsx",
        sum_column="HDI Bound Premium", policy_query=False, carrier="HDI", split=False,
    ),
    Country(
        "chaucer", "Chaucer AC", "ChaucerAccountCurrentSMResults432.csv", "US", "Day 10",
        ("chaucer_master_gate", "chaucer_limits", "chaucer_date_book", "carrier_ac_formats"),
        CHAUCER_COLUMNS,
        {b: f"ChaucerAccountCurrent-{{Month}} {{YYYY}} ({b}).xlsx"
         for b in (T.CHAUCER_POST_JULY_2024, T.CHAUCER_POST_OCT_2025)},
        "ChaucerAccountCurrent-%B %Y.xlsx",
        sum_column="Chaucer Bound Premium", policy_query=False, carrier="Chaucer", split=False,
        extra_joins=(STM_LIMITS_JOIN,),
    ),
    Country(
        "msig-us", "MSIG US AC", "MSIGUSAccountCurrentResults794.csv", "US", "Day 10",
        ("msig_us_master_gate", "msig_us_limits", "msig_us_ny_book", "carrier_ac_formats"),
        MSIG_US_COLUMNS,
        {T.MSIG_US_MAIN: "Coalition - MSIG US - {Month} {YYYY} BDX Report.xlsx",
         T.MSIG_US_NY: "Coalition - MSIG US - Transverse - {Month} {YYYY} BDX Report.xlsx"},
        "MSIGUSAccountCurrent - %B %Y.xlsx",
        sum_column="MSIG Bound Premium", policy_query=False, carrier="MSIG", split=False,
        extra_joins=(STM_LIMITS_JOIN,), file_columns={T.MSIG_US_NY: MSIG_US_NY_COLUMNS},
    ),
    Country(
        "fortegra", "Fortegra AC", "FortegraAccountCurrentSTMSampleResults693.csv", "US", "Day 10",
        ("fortegra_master_gate", "fortegra_premiums", "carrier_ac_formats"),
        FORTEGRA_COLUMNS, {ALL: "FortegraAccountCurrent - {Month} - {YYYY}.{MM}.xlsx"},
        "FortegraAccountCurrent - %B - %Y.%m.xlsx",
        sum_column="Fortegra Bound Premium", policy_query=False, carrier="Fortegra", split=False,
        extra_joins=(dataclasses.replace(STM_LIMITS_JOIN, left_col=KEY),
                     dataclasses.replace(MPL_JOIN, left_col="Coalition Policy Number")),
        master_columns="Fortegra Quota Share",
    ),
    Country(
        "zurich", "Zurich AC", "ZurichAccountCurrentSTMResults88.csv", "AC", "Day 10",
        ("zurich_master_gate", "zurich_ac_surcharge"),
        T.ZURICH_AC_COLUMNS,
        {ZURICH_INTERNAL: "Zurich Account Current File - {M}.{YYYY} (internal).xlsx",
         ZURICH_EXTERNAL: "Zurich Account Current File - {M}.{YYYY}.xlsx"},
        "Zurich Account Current File - {M}.%Y (internal).xlsx",
        sum_column="Gross Premium", policy_query=False, carrier="Zurich", split=False,
        master_report=MPL_MASTER, copies=True,
        sent_files={ZURICH_INTERNAL: ("Zurich Account Current File - {M}.{YYYY} (internal).xlsx", None),
                    ZURICH_EXTERNAL: ("Zurich Account Current File - {M}.{YYYY}.xlsx", None)},
    ),
    Country(
        "zurich-premium", "Exec Risks Zurich Premium Report", ZURICH_PREMIUM_SAMPLE, "Premium", "Day 10",
        ("zurich_premium_master_gate", "zurich_premium_columns"),
        ZURICH_PREMIUM_COLUMNS,
        {ZURICH_INTERNAL: "ZurichPremiumDataFileResults{M}{YYYY} - Premium (internal).xlsx",
         ZURICH_EXTERNAL: "ZurichPremiumDataFileResults{M}{YYYY} - Premium.xlsx"},
        "ZurichPremiumDataFileResults{M}%Y (internal).xlsx",
        sum_column="Total Price", policy_query=False, carrier="Zurich", split=False,
        master_report=MPL_MASTER, copies=True, id_join=ZURICH_TXN_JOIN, master_left="Txn Internal ID",
        file_columns={ZURICH_EXTERNAL: ZURICH_PREMIUM_EXTERNAL_COLUMNS}, file_renames=ZURICH_CARRIER_RENAMES,
        sent_files={ZURICH_INTERNAL: ("ZurichPremiumDataFileResults{M}{YYYY} (internal).xlsx", "Premium"),
                    ZURICH_EXTERNAL: ("ZurichPremiumDataFileResults{M}{YYYY}.xlsx", "Premium")},
    ),
    Country(
        "zurich-crime", "Zurich Crime Premium", "Zurich Crime Premium 2026-12-09.csv", "Crime", "Day 10",
        ("zurich_crime_master_gate",),
        ZURICH_CRIME_COLUMNS,
        {ZURICH_INTERNAL: "ZurichPremiumDataFileResults{M}{YYYY} - Crime (internal).xlsx",
         ZURICH_EXTERNAL: "ZurichPremiumDataFileResults{M}{YYYY} - Crime.xlsx"},
        "ZurichPremiumDataFileResults{M}%Y (internal).xlsx",
        sum_column="Premium", policy_query=False, carrier="Zurich", split=False, master_report=MPL_MASTER, copies=True,
        id_join=dataclasses.replace(ZURICH_TXN_JOIN, left_col=f"{T.AC_PREFIX} Netsuite Transaction ID"),  # the cut renames it
        master_left="Txn Internal ID",
        file_columns={ZURICH_EXTERNAL: ZURICH_CRIME_EXTERNAL_COLUMNS}, file_renames=ZURICH_CARRIER_RENAMES,
        sent_files={ZURICH_INTERNAL: ("ZurichPremiumDataFileResults{M}{YYYY} (internal).xlsx", "Crime"),
                    ZURICH_EXTERNAL: ("ZurichPremiumDataFileResults{M}{YYYY}.xlsx", "Crime")},
    ),
)}
DAY10_OTC_CARRIERS = ("hartford", "hdi-can", "chaucer", "msig-us", "fortegra", "zurich", "zurich-premium", "zurich-crime")
"""The Day 10 carriers ported from otc on 2026-12-09 (otc's output is their parity target)."""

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
    policy_query, checks = None, {}
    if any(c.policy_query for c in countries):
        policy_query = A._report_for(sources, POLICY_QUERY_REPORT, POLICY_QUERY_SAMPLE)
        done += M._ensure_prep(client, policy_query, POLICY_QUERY_PREP)
        checks = A._function_ids(client, EU_CHECKS, VALIDATIONS_FILE)
    retired = {s["source_id"]: s["source_name"] for s in sources if s["source_name"] in RETIRED_REPORTS}

    for country in countries:
        try:
            ac = A._report_for(sources, country.report, country.sample or None)
        except LookupError:
            done.append(f"{country.report}: skipped, no such pipeui report yet (register its NetSuite search first)")
            continue
        sid = ac["source_id"]
        key = KEY if country.master_columns else f"{T.AC_PREFIX} {KEY}"
        own_master = A._report_for(sources, *country.master_report) if country.master_report else master
        if country.master_report:
            done += _ensure_master_settings(client, own_master, country.master_report[1])
        joins = []
        if country.id_join is not None:
            right = A._report_for(sources, country.id_join.report, country.id_join.sample)
            if country.id_join.prep is not None:
                done += M._ensure_prep(client, right, country.id_join.prep)
            joins.append((right, country.id_join.prep is not None, country.id_join.right_col, country.id_join.left_col))
        joins += [(own_master, True, f"{T.MASTER_COLUMNS_PREFIX}{KEY}", None) if country.master_columns
                  else (own_master, False, KEY, country.master_left)] \
            + ([(policylist, True, "PL Internal ID", None)] if country.split else []) \
            + ([(policy_query, True, PQ_POLICY_KEY, f"{T.AC_PREFIX} Coalition Policy Number")]
               if country.policy_query else [])
        for extra in country.extra_joins:
            try:
                right = A._report_for(sources, extra.report, extra.sample)
            except LookupError:
                done.append(f"{country.report}: no {extra.report} report yet (register it, then re-run setup)")
                continue
            if extra.prep is not None:
                done += M._ensure_prep(client, right, extra.prep)
            transformed = extra.prep is not None if extra.transformed is None else extra.transformed
            joins.append((right, transformed, extra.right_col, extra.left_col))
        if _set_members(client, country.function_set) not in (None, [fn[n] for n in country.members]):
            done.append(f"{country.function_set}: updated its functions")
        set_id = client.save_function_set(
            country.function_set, [fn[n] for n in country.members],
            f"Allianz {country.label} account current ({country.day}): the month's Master rows, otc's "
            f"formatting, and Book for the New Allianz split (Multi-National → {T.BOOK_MN}; else Runoff "
            f"before {T.RUNOFF_BEFORE:%m/%d/%Y}; else 1bn+ when Insurance Program is Large Market, else Sub1bn)."
            if country.split else
            f"{country.carrier} {country.label} account current ({country.day}): the month's Master rows and otc's "
            f"formatting" + (f", with Book for its files ({' / '.join(country.files)})." if country.filtered else "."),
        )
        if country.report_steps:
            done += M._ensure_prep(client, ac, aus_uk_prep())
            done += _save_outputs(client, sid, country)
            key = f"{ADDR} {KEY}"
            for output in client.outputs(sid)["outputs"]:
                done += _wire(client, output["output_id"], joins, key, set_id, country, output["name"])
        else:
            if country.master_columns:
                done += _drop_prefix(client, sid, country.report)
                done += _ensure_master_filter(client, sid, country)
            elif A._ensure_function_step(client, sid, fn[PREFIX_STEP], PREFIX_STEP):
                done.append(f"{country.report}: attached {PREFIX_STEP}")
            done += _drop_joins(client, sid, retired, country.report)
            done += _wire(client, sid, joins, key, set_id, country, country.report)
            renamed = {new for renames in (country.file_renames or {}).values() for new in renames.values()}
            every = dict.fromkeys(c for book in [None, *country.files] for c in
                                  (country.columns if book is None else country.build_columns(book))
                                  if book is None or c in country.columns or c not in renamed)
            pipeline_columns = {"columns": list(every) + (["Book"] if country.filtered else []), "excluded": []}
            done += _ensure_select(client, sid, pipeline_columns, country.report)
            done += _save_outputs(client, sid, country)
            done += _ensure_output_renames(client, sid, country)
            if country.policy_query:
                for name in EU_CHECKS:
                    if A._ensure_function_step(client, sid, checks[name], name):
                        done.append(f"{country.report}: attached the {name} check")
    return done


def _ensure_output_renames(client, sid: str, country: Country) -> list[str]:
    """Each output's ``file_renames`` as a rename step on that output (pipeui runs a rename last, after
    the output's select_columns)."""
    done = []
    for output in client.outputs(sid)["outputs"]:
        renames = (country.file_renames or {}).get(output["name"])
        steps = [s for s in client.pipeline(output["output_id"]) if s.get("builtin_type") == "rename"]
        if not renames:
            continue
        config = {"renames": renames}
        if steps and steps[0]["builtin_config"] == config:
            continue
        for step in steps:
            client.detach_builtin(output["output_id"], step["step_id"])
        client.attach_builtin(output["output_id"], "rename", config)
        done.append(f"{country.report}: {output['name']} renames {renames}")
    return done


def _ensure_master_settings(client, master: dict, sample: str) -> list[str]:
    """A Masterfile report other than the Cyber one (the MPL Master): loads its 'Master' sheet,
    replacing every row, like ``allianz-us-bdx setup`` does for the Cyber Master."""
    from finance_tools.bdx_reports.manifest import BDX_REPORTS

    spec = next((r for r in BDX_REPORTS if r.sheet_name and re.fullmatch(r.pattern, Path(sample).stem)), None)
    if spec is None:
        return []
    wanted = {"sheet_name": spec.sheet_name, "ingestion_method": spec.ingestion_method, "pattern": spec.pattern}
    if any(master.get(k) != v for k, v in wanted.items()):
        client.patch_source(master["source_id"], wanted)
        return [f"{master['source_name']}: loads the {spec.sheet_name!r} sheet, replacing all rows"]
    return []


def _drop_prefix(client, sid: str, label: str) -> list[str]:
    """Removes the prefix step from a report that joins the Master's transformed output instead."""
    done = []
    for step in client.pipeline(sid):
        if step.get("set_name") == PREFIX_STEP:
            client.detach_step(sid, step["source_function_map_id"])
            done.append(f"{label}: removed {PREFIX_STEP}")
    return done


def _ensure_master_filter(client, sid: str, country: Country) -> list[str]:
    """The SQL filter that cuts a big search to the Master's rows for the carrier (quota share > 0)."""
    config = {"column": f"{T.MASTER_COLUMNS_PREFIX}{country.master_columns}", "operator": "gt", "value": 0}
    existing = [s for s in client.pipeline(sid) if s.get("builtin_type") == "filter"]
    if any({k: s["builtin_config"].get(k) for k in config} == config for s in existing):
        return []
    for s in existing:
        client.detach_builtin(sid, s["step_id"])
    client.attach_builtin(sid, "filter", config)
    return [f"{country.report}: filters on {config['column']} > 0 (SQL) before its set"]


def _drop_joins(client, owner: str, retired: dict[str, str], label: str) -> list[str]:
    """Removes joins to ``retired`` reports (source_id → name)."""
    done = []
    for step in client.pipeline(owner):
        right = (step.get("builtin_config") or {}).get("right_source_id")
        if step.get("builtin_type") == "join" and right in retired:
            client.detach_builtin(owner, step["step_id"])
            done.append(f"{label}: removed the {retired[right]} join")
    return done


def _wire(client, owner: str, joins: list, left_key: str, set_id: str, country: Country, label: str) -> list[str]:
    """Joins (left, on ``left_key`` unless the join names its own left column), then the
    country's set, on a report or one output."""
    done = []
    steps = client.pipeline(owner)
    joined = {s["builtin_config"]["right_source_id"]: s for s in steps if s.get("builtin_type") == "join"}
    for right, transformed, right_col, left_col in joins:
        left_col = left_col or left_key
        config = {
            "right_source_id": right["source_id"], "join_type": "left", "use_transformed": transformed,
            "on": [{"left_col": left_col, "right_col": right_col}], "keep_columns": "all",
        }
        existing = joined.get(right["source_id"])
        if existing is not None:
            if {k: existing["builtin_config"].get(k) for k in config} != config:
                client.patch_builtin(owner, existing["step_id"], config)
                done.append(f"{label}: updated the {right['source_name']} join ({left_col} = {right_col})")
            continue
        client.attach_builtin(owner, "join", config)
        done.append(f"{label}: joined {right['source_name']} on {left_col} = {right_col}")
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
        if step.get("builtin_type") == "filter" and \
                str((step.get("builtin_config") or {}).get("column", "")).startswith(T.MASTER_COLUMNS_PREFIX):
            return 1.5  # the Master filter: after the joins, before the set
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


def render_name(template: str, month: str) -> str:
    """An output file name as pipeui's build fills it for ``month`` (YYYY-MM): {YYYY} {MM} {M} {Month}."""
    import calendar
    year, mm = month.split("-")
    return (template.replace("{YYYY}", year).replace("{MM}", mm).replace("{M}", str(int(mm)))
            .replace("{Month}", calendar.month_name[int(mm)]))


def split_files(account_current: Path, country: Country, month: str) -> dict[str, Path]:
    """Book → the month's sent split file (the New Allianz names), wherever it sits under the month
    (empty books are filed under ``<Day>/NA`` with an ``_NA`` suffix). Names match case-insensitively:
    analysts save 'sub1bn' as often as 'Sub1bn'."""
    on_drive: dict[str, list[Path]] = {}
    for path in month_folder(account_current, month).rglob("*.xlsx"):
        name = re.sub(r"_na\.xlsx$", ".xlsx", path.name.lower())
        on_drive.setdefault(name, []).append(path)
    found = {}
    for book, template in country.files.items():
        name = render_name(template, month)
        hits = sorted(on_drive.get(name.lower(), []))
        if hits:
            found[book] = hits[0]
    return found


def single_files(account_current: Path, country: Country, month: str) -> list[Path]:
    """The file(s) sent before the split (otc's names: one, or Allianz UK's Primary and Excess), in
    the month's Day folder or its ``Allianz Master Files`` folder (where Oct 2026 kept otc's UK
    files). Empty when none of them is there."""
    stamp = pd.Timestamp(f"{month}-01")
    names = (country.sent_name,) if isinstance(country.sent_name, str) else country.sent_name
    day = month_folder(account_current, month) / country.day
    found = []
    for pattern in names:
        name = stamp.strftime(pattern).replace("{M}", str(stamp.month))
        path = next((p for p in (day / name, day / "Allianz Master Files" / name) if p.exists()), None)
        if path is not None:
            found.append(path)
    return found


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
              *T.MASTER_KEPT}
    return pd.read_excel(path, sheet_name="Master", usecols=lambda c: c in wanted)


def read_policylist_split(path: Path) -> pd.DataFrame:
    """``PL Internal ID`` / ``PL Insurance Program`` / ``PL Multi-National Policy`` from a PolicyList
    export (as the report's prep makes them)."""
    import duckdb

    return duckdb.connect().execute(
        'SELECT DISTINCT ON ("Internal ID") TRY_CAST("Internal ID" AS BIGINT) AS "PL Internal ID", '
        '"Insurance Program" AS "PL Insurance Program", "Multi-National Policy" AS "PL Multi-National Policy" '
        'FROM read_csv(?, all_varchar=true, header=true)', [str(path)],
    ).df()


def offline_books(export: pd.DataFrame, master: pd.DataFrame, policylist: pd.DataFrame | None,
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
    if policylist is not None:
        con.register("pl", policylist)
        sql = f'SELECT j.*, pl.* FROM ({sql}) j LEFT JOIN pl ON j."{prefix} Internal ID" = pl."PL Internal ID"'
    joined = con.execute(sql).df()
    gate = getattr(T, next(n for n in country.members if n.endswith("_master_gate")))
    out = T.allianz_intl_book(gate(joined))
    if "allianz_uk_layer_book" in country.members:
        out = T.allianz_uk_layer_book(out)
    return out[[KEY, "Book", "Policy Effective Date", "Insurance Program (split)", "Multi-National (split)"]]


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
    no_program: list[str]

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
        if self.no_program:
            lines.append(f"  new-paper rows with no Insurance Program (sent on Sub1bn): {self.no_program[:10]}")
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
    pl = read_policylist_split(policylist) if policylist else None
    books = offline_books(export, master, pl, country)
    split = split_files(account_current, country, month) if country.split else {}
    sent: dict[str, set[str]] = {}
    built: dict[str, set[str]] = {}
    if split:
        for book in country.books:
            name = book
            sent[name] = _ids(A.read_deliverable(split[book])) if book in split else set()
            built[name] = _ids(books[books["Book"] == book])
    else:
        singles = single_files(account_current, country, month)
        if not singles:
            raise FileNotFoundError(f"No sent {country.label} file for {month}")
        sent["all"] = set().union(*(_ids(A.read_deliverable(p)) for p in singles))
        built["all"] = _ids(books)
    program = books["Insurance Program (split)"]
    new_paper = books["Book"].astype(str).str.endswith((T.BOOK_SUB1BN, T.BOOK_1BN)) \
        & ~books["Book"].astype(str).str.endswith(T.BOOK_MN)
    no_program = books[new_paper & (program.isna() | (program == ""))] if country.split else books[:0]
    return TransactionParity(f"{country.carrier} {country.label}", month, sent, built, sorted(no_program[KEY].astype(str)))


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
    split = split_files(account_current, country, month) if country.filtered else {}
    frames = {book: A.read_deliverable(paths[book]) for book in country.files}
    for book, frame in frames.items():
        if list(frame.columns) != list((country.file_columns or {}).get(book, country.columns)):
            lines.append(f"{book}: built columns differ from the configured list")
    if country.sent_files:
        on_drive = {p.name.lower(): p for p in month_folder(account_current, month).rglob("*.xlsx")}
        for book, (template, sheet) in country.sent_files.items():
            name = render_name(template, month)
            path = on_drive.get(name.lower())
            if path is None:
                lines.append(f"{book}: no sent {name}; built {len(frames[book])} rows")
                continue
            sent = pd.read_excel(path, sheet_name=sheet or 0, dtype=str)
            label = f"{book} ({name}{f' [{sheet}]' if sheet else ''})"
            lines += [f"{book}: header {p}" for p in _header_diff(list(frames[book].columns), list(sent.columns))]
            lines.append(A.parity_report([_compare(label, frames[book], sent)]))
        return built, lines
    if split:
        for book in country.books:
            name = book
            if book not in split:
                lines.append(f"{name}: no sent file; built {len(frames[book])} rows")
                continue
            sent = A.read_deliverable(split[book])
            lines += [f"{name}: header {p}" for p in _header_diff(list(frames[book].columns), list(sent.columns))]
            lines.append(A.parity_report([_compare(name, frames[book], sent)]))
        return built, lines
    singles = single_files(account_current, country, month)
    if not singles:
        lines.append(f"No sent {country.label} file for {month} in {country.day}")
        return built, lines
    sent = pd.concat([A.read_deliverable(p) for p in singles], ignore_index=True)
    together = pd.concat(frames.values(), ignore_index=True)
    lines += [f"header {p}" for p in _header_diff(list(together.columns), list(sent.columns))]
    names = " + ".join(p.name for p in singles)
    lines.append(A.parity_report([_compare(f"{country.label} ({names})", together, sent)]))
    return built, lines


def _compare(name: str, built: pd.DataFrame, sent: pd.DataFrame) -> A.BookParity:
    """``compare_book`` with the sent file's Phising/Phishing alias applied to both sides (the AUS
    UK format spells it 'Phishing' now), and the sent file's helper columns left out."""
    sent = sent[[c for c in sent.columns if not str(c).startswith("Unnamed:") and c != "Segment"]]
    built = built.rename(columns=A.HEADER_ALIASES)
    if built[KEY].duplicated().any() or sent[KEY].duplicated().any():
        shared = [c for c in sent.columns if c in built.columns]
        built, sent = _occurrence_keys(built, shared), _occurrence_keys(sent, shared)
    return A.compare_book(name, built, sent)


def _occurrence_keys(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """A file with several rows per Internal ID (Zurich's surcharge rows, its Crime lines): each row's
    ``Internal ID`` becomes ``<id>#<n>``, n its place among the ID's rows ordered by their (normalised)
    cells, so both sides pair up the same way whatever order they were written in."""
    text = df[columns].map(A._normalise_cell).astype(str).agg("\x1f".join, axis=1)
    order = df.assign(_text=text).sort_values([KEY, "_text"], kind="stable")
    n = order.groupby(KEY).cumcount().astype(str)
    out = df.copy()
    out[KEY] = df[KEY].astype(str) + "#" + n.reindex(df.index)
    return out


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
