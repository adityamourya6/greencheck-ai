# Evidence catalog

This release contains a hand-curated snapshot of Delta Air Lines, Shell and H&M Group disclosures. Join the `source` column in [evidence.csv](evidence.csv) to the matching key in [sources.json](sources.json). Each row carries its own reporting period, metric, scope, boundary and table or section locator. Publication details and the retrieval date live in the source register.

| Dataset | Selection and normalization |
| --- | --- |
| Delta | Scope 1 and location-based Scope 2 totals from the 2024 inventory, in tonnes CO₂e. The airline’s net-zero and intensity targets use its 2025 disclosures. The SAF target is from its 2023 ESG report. |
| Shell | Scope 1 and market-based Scope 2 from the 2023 sustainability report. Multiply millions of tonnes by one million. Net combined Scope 1+2 inventory values and the 2030 reduction target come from the 2025 annual report. The 2050 commitment is documented in the company FAQ. |
| H&M Group | Scope 3 chart values from the 2025 report, which use a restated series and exclude indirect use-phase emissions. The chart rounds historical figures. The two 2030 targets come from the 2024 report. |

All records are company-reported. A target row documents a commitment as disclosed in the cited edition. A blank value is missing or inapplicable. It never represents zero. No row in this release establishes independent assurance. Subtracting two rounded inventory values can give a slightly different percentage from a publisher’s calculation using unrounded data.

The inventory column `precision` is the display increment in tonnes used for rounding checks. Delta's inventory table presents whole tonnes, including its 2022 Scope 1 total of 30,741,000. Shell's selected charts and tables display whole millions of tonnes. The selected H&M chart displays its series in steps of one thousand tonnes. Comparisons allow half a display increment on either side of each reported total. This convention captures display rounding only. Inventory estimation error and assurance are separate questions.

[examples.json](examples.json) contains original illustrative wording for the dashboard and automated tests. Only evidence rows are transcribed facts. Test assertions and examples are not company quotations.

To add a series, choose a unique stable ID, add its primary publication to the source register, retain its methods and exclusions, and include a known-value verification test. The calculation requires both endpoints to use the same source edition, company, scope, metric, boundary and unit.
