# T7.1 Timing benchmark

Mode: `fast`
Measured runs per scenario: `30`
Warm-up runs per scenario: `3` (excluded)

P95 is calculated by the empirical nearest-rank method: after ascending sorting, P95 = x_(ceil(0.95*N)).

## Results

| scope | component | scenario | N | mean ms | median ms | min ms | max ms | P95 ms | stdev ms | CV % |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| scenario | eml | legitimate_with_pdf_attachment | 30 | 14955.389 | 18396.255 | 10179.956 | 18885.316 | 18796.378 | 4004.549 | 26.78 |
| scenario | eml | legitimate_without_attachment | 30 | 17950.151 | 19904.963 | 10752.388 | 74726.693 | 20444.231 | 11554.101 | 64.37 |
| scenario | eml | phishing_without_attachment | 30 | 18763.874 | 23244.036 | 12593.086 | 23695.481 | 23633.845 | 5115.859 | 27.26 |
| scenario | pdf_fast | document19_pdf_19_pages | 30 | 3495.517 | 4287.983 | 2341.941 | 4454.635 | 4452.677 | 960.805 | 27.49 |
| scenario | pdf_fast | small_pdf_1_page | 30 | 548.598 | 657.803 | 357.025 | 767.22 | 710.712 | 158.106 | 28.82 |
| scenario | text_fast | legitimate_longer | 30 | 106089.577 | 131696.049 | 64160.334 | 136949.468 | 136891.94 | 32747.292 | 30.87 |
| scenario | text_fast | legitimate_short | 30 | 14773.738 | 18098.7 | 9900.314 | 18476.483 | 18426.667 | 3925.188 | 26.57 |
| scenario | text_fast | phishing_social_engineering | 30 | 17094.386 | 21251.917 | 10247.621 | 21708.187 | 21634.3 | 4794.835 | 28.05 |
| component_equal_scenario_aggregate | eml | ALL_EQUAL_WEIGHT | 90 | 17223.138 | 18546.304 | 10179.956 | 74726.693 | 23528.615 | 7743.658 | 44.96 |
| component_equal_scenario_aggregate | pdf_fast | ALL_EQUAL_WEIGHT | 60 | 2022.057 | 1554.58 | 357.025 | 4454.635 | 4437.296 | 1635.212 | 80.87 |
| component_equal_scenario_aggregate | text_fast | ALL_EQUAL_WEIGHT | 90 | 45985.9 | 21251.917 | 9900.314 | 136949.468 | 136331.37 | 46790.691 | 101.75 |

## Interpretation note

The component aggregate is an equal-scenario benchmark aggregate. It must not be interpreted as the average latency of a real corporate stream unless the real stream has the same scenario distribution.
