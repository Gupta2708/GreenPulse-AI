# GreenPulse AI — AHP judgement form (for the mentor)

The decision engine ranks every 50 m campus cell for greening priority using four
measured criteria. **AHP (Analytic Hierarchy Process)** turns expert judgements
into weights. Please answer the six comparisons below (about 10 minutes).

## The four criteria

| Criterion | What it measures | Data source |
|---|---|---|
| **Heat** | Mean summer (Apr–Jun) land surface temperature, 2014–2025 | Landsat 8/9 thermal |
| **Vegetation deficit** | How little vegetation a cell has (1 − mean NDVI, 2018–2025) | Sentinel-2 |
| **Confirmed decline** | Rate of NDVI loss, counted only where it is statistically significant in the monthly test and the yearly slope is also negative | Sentinel-2 monthly series |
| **Built-up** | How paved/roofed the cell is (NDBI) | Sentinel-2 |

## Scale

| Value | Meaning |
|---|---|
| 1 | Both equally important |
| 3 | First is moderately more important |
| 5 | First is strongly more important |
| 7 | First is very strongly more important |
| 9 | First is extremely more important |
| 1/3, 1/5, 1/7, 1/9 | The **second** is more important (same scale) |

2, 4, 6, 8 can be used for in-between judgements.

## Comparisons

For deciding **where on campus to plant trees first**, how much more important is…

| # | First criterion | vs | Second criterion | Your value | Team draft |
|---|---|---|---|---|---|
| 1 | Heat | vs | Vegetation deficit | ____ | 1 |
| 2 | Heat | vs | Confirmed decline | ____ | 2 |
| 3 | Heat | vs | Built-up | ____ | 3 |
| 4 | Vegetation deficit | vs | Confirmed decline | ____ | 2 |
| 5 | Vegetation deficit | vs | Built-up | ____ | 3 |
| 6 | Confirmed decline | vs | Built-up | ____ | 2 |

The team draft gives weights: heat 0.35, vegetation deficit 0.35, confirmed
decline 0.19, built-up 0.11 (consistency ratio 0.004; anything below 0.10 is
acceptable).

## After the mentor fills it in

1. Open `backend/ml/decision_config.json`.
2. Replace the six numbers under `"ahp" → "judgements"` (use decimals for
   fractions, e.g. 1/3 → 0.3333) and change `"source"` to e.g.
   `"Mentor judgements, <date>"`.
3. Run `python -m ml run` (or the Colab notebook). The new weights, consistency
   ratio, ranking, robustness checks and planting plan are recomputed.
4. If the consistency ratio is 0.10 or more, the run still works but reports
   `consistent_cr_below_0_10: false`. Revisit the most contradictory pair.
