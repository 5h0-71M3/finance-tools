# BDX Manual-Build Wiki

These pages explain how to build each carrier's BDX **by hand in Excel**, matching what the code
produces. They're written for an analyst who isn't running the code. Depending on the carrier,
that code is the otc script (`otc/src/carrier/bdx.py`), a pipeui pipeline
(`finance-tools/src/finance_tools/pipeui_functions/`) or the Lloyds Risk page
(`finance-tools lloyds-risk-bdx`).

Each page stands on its own and follows the same structure:

- **Overview**: the carrier, the cadence (Day 1/3/5/10/15) and what gets delivered.
- **Reports**: every source report, where it comes from in NetSuite or Looker, and any joins. Joins
  are written as Excel lookups (VLOOKUP / XLOOKUP / INDEX-MATCH), with the key column named on both
  sides.
- **Formatting**: numbered by-hand Excel steps.
- **Renames and Deletions / Output**: column renames, dropped columns, the output file name and
  format, and carrier-specific caveats.
- **Running it in pipeui** (or on the Lloyds Risk page), where that applies: which sources to load,
  what files come out, and which validations run.

When a carrier is built in both otc and pipeui, its page lists every difference between the two.
Tie-out differences only matter when they're over $0.05.

| Carrier | Cadence | Built in | Page | Notes |
|---|---|---|---|---|
| Chaucer | Day 10 | otc script; pipeui | [Chaucer-BDX-Process.md](Chaucer-BDX-Process.md) | Search 6170 + STM Surplus 3.0 on `Internal ID`. Master gate. Limits × Chaucer % once (five sublimits were double-applied through October 2026; fixed 2026-11-20). Sent copies split Post July 2024 / Post October 2025 plus NJ tabs by hand. Tied out to October 2026. pipeui (2026-12-09) builds both split files (not the NJ tabs). The November 2026 send left the limits at 100%: open question. |
| Zurich | Day 10 | otc script; pipeui | [Zurich-BDX-Process.md](Zurich-BDX-Process.md) | Search 6188 + Looker Premium (3064) and Crime (3063) + STM transaction export for `Internal ID`. Three pieces: AC file, Premium/Crime workbook, control. Sent copies get by-hand edits (steps 19-22). Tied out to October 2026. pipeui (2026-12-09): three reports on the MPL Master, internal and Zurich copies; Crime needs `allianz-intl-bdx zurich-crime` first. |
| HDI (Canada) | Day 10 | otc script; pipeui | [HDI-BDX-Process.md](HDI-BDX-Process.md) | `HDICanadaResults` (search 7943) is the only report; Australia rows removed. The saved search already applies quota share, so don't multiply limits. Values go out as exported, saved as `.xlsx`. Tied out to October 2026. pipeui (2026-12-09) splits HDI / Global SE on `HDI Global SE`; ties October and November 2026. |
| HDI Australia | Day 10 | otc script; pipeui | [HDI-Australia-BDX-Process.md](HDI-Australia-BDX-Process.md) | Two files: AUS format (search 10442: GST, stamp duty, state columns × HDI Quota Share) and Canada format (the Australia rows of `HDICanadaResults`). pipeui builds the AUS format as `.xlsx` (ties October and November 2026); the Canada format waits on a new NetSuite search. |
| Fortegra | Day 10 | otc script; pipeui | [Fortegra-BDX-Process.md](Fortegra-BDX-Process.md) | Search 6282 + STM Surplus 3.0 + MPL - Premium Breakdown (look 3551) for the MPL / Cyber split (steps 6a-6j). Master gate. Sent copy: zero-fill `Non-IT Vendor CBI` and hand-enter MPL premiums the Looker report shows as $0.00. Tied out to October 2026. pipeui (2026-12-09) matches otc on every cell; DELETED IDs keep their policy number. |
| Hartford UK | Day 10 | otc script; pipeui | [Hartford-UK-BDX-Process.md](Hartford-UK-BDX-Process.md) | Search 9108 is the only report; no quota share on limits. Saved as `.xlsx`; sent copy split Primary / Excess by hand. The Hartford ITD report (finance-tools `generate-hartford-itd`) is a separate deliverable. Tied out to October 2026. pipeui (2026-12-09) splits Primary / Excess on `Excess Layer`. |
| Allianz US (Runoff) | Day 5 | otc script; pipeui | [Allianz-US-Runoff-BDX-Process.md](Allianz-US-Runoff-BDX-Process.md) | Policies effective before 7/13/2026 (or with no date). 142 columns as sent in October 2026 (`Phishing Sublimit`). MPL quota share applied once in pipeui and twice in otc. TRIA left out of net cyber. Commission columns blanked in pipeui. $0 endorsements dropped, so fewer lines than the Master. |
| Allianz US (Large Market) | Day 5 | otc script; pipeui | [Allianz-US-Large-Market-BDX-Process.md](Allianz-US-Large-Market-BDX-Process.md) | New paper from 7/13/2026. Admitted / Non-Admitted CSVs, plus a Multi-National `.xlsx` in pipeui. October 2026 layout: Admitted / MN 151 columns (bookroll, `NYFTZ`, State Fee, Kentucky), Non-Admitted 145. `Allianz Bookroll` from the Expo list. otc files built before 2026-11-20 also carried the Runoff rows (fixed). |
| Allianz UK | Day 5 | pipeui; otc script | [Allianz-UK-BDX-Process.md](Allianz-UK-BDX-Process.md) | Search 6548 plus STM Surplus 3.0 and Looker Customer Type. Eight files: Primary / Excess (`Excess Layer`) × Runoff / Sub1bn / 1bn+ / IIP1bn+. `Per Event Limit` at Allianz's share. Ties every cell of the October 2026 send. |
| Allianz UK Branch of GmbH | Day 10 | otc script; pipeui | [Allianz-UK-Branch-of-GmbH-BDX-Process.md](Allianz-UK-Branch-of-GmbH-BDX-Process.md) | France's build with search 11161, its own subsidiary and filename. otc and pipeui filter on different subsidiaries. |
| Allianz France | Day 10 | otc script; pipeui | [Allianz-France-BDX-Process.md](Allianz-France-BDX-Process.md) | Search 10174. Fixed 109-column order. pipeui fills a 9% `FR Tax Amount` on rows with no tax (uncommitted). |
| Allianz Sweden | Day 10 | otc script; pipeui | [Allianz-Sweden-BDX-Process.md](Allianz-Sweden-BDX-Process.md) | Search 9851, 72-column export, 92 columns out. |
| Allianz Germany | Day 5 | otc script; pipeui | [Allianz-Germany-BDX-Process.md](Allianz-Germany-BDX-Process.md) | Search 9002 plus Looker 4440 tax columns. Taxes and limits signed to Total Bound Premium. pipeui adds `SL Tax Amount`. |
| Allianz Denmark | Day 5 | otc script; pipeui | [Allianz-Denmark-BDX-Process.md](Allianz-Denmark-BDX-Process.md) | Search 10110 (v2). Like Germany. otc ships two extra `_looker` columns. pipeui fills a 1.1% `DK Tax Amount`. |
| Allianz Australia | Day 5 | otc script; pipeui | [Allianz-Australia-BDX-Process.md](Allianz-Australia-BDX-Process.md) | Two files: AUS format (7537) and UK format (8187). State columns × quota share but totals aren't, so the states won't add up to the totals on partial-share rows. |
| MSIG US | Day 10 | otc script; pipeui | [MSIG-US-BDX-Process.md](MSIG-US-BDX-Process.md) | Search 10165 + STM Limits. Two deliverables: `Coalition - MSIG US - <Month> <YYYY> BDX Report.xlsx` and a by-hand Transverse file holding the NY rows (sheet `NY`). Tied out to October 2026. pipeui (2026-12-09) builds both files; ties October and November 2026. |
| MSIG Australia | Day 10 | otc script; pipeui | [MSIG-Australia-BDX-Process.md](MSIG-Australia-BDX-Process.md) | Steps follow pipeui (105 columns), which ties out exactly. October 2026 was actually sent in the 60-column otc layout; see the page for which layout MSIG received. |
| Aspen | Day 10 | otc script | [Aspen-BDX-Process.md](Aspen-BDX-Process.md) | V2 (`/aspen` route) is documented as live; V1 still runs in `/day10`. Limit running totals from the STM transaction report. V2 appears to double-count running totals; confirm which file is sent. |
| Vantage | Day 3 (otc: `/day1` route) | pipeui; otc script | [Vantage-BDX-Process.md](Vantage-BDX-Process.md) | One CSV, `VantageAccountCurrentResults<YYYY><MM>.csv`. Rows gated on the Master's Vantage share. All STM limits × Vantage share. `Employee Count` / `Attachment Point` from Antares. `Module` and `Sequence` derived. |
| Lloyds Risk | Day 5 | Lloyds Risk page | [Lloyds-Risk-BDX-Process.md](Lloyds-Risk-BDX-Process.md) | Four `.xlsx` files (UK / Canada × SS24 / SS25). Each policy keeps last month's UMR, else the Looker UMR. Blanks become 0. Replaces the Day 5 Excel template. |

"otc script; pipeui" means both can build the file. The page follows whichever one is used for the
monthly run and notes where the other differs.
