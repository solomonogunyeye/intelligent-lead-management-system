# LEADLIFT visual system and anti-slop review

## Design direction
A calm, high-trust client-operations workspace: midnight navigation, cool pale canvas, legible ink, restrained cobalt action color, and mint/coral status accents. Dense operational data remains in native tables; large whitespace and oversized hero art are intentionally avoided. CSS is scoped to Streamlit's stable test IDs and BaseWeb controls, with a compact mobile breakpoint.

## 20-rule rendered-screen matrix
| # | Review rule | Implementation evidence | Rendered-screen evidence |
|---|---|---|---|
| 1 | Consistent spacing scale | Streamlit spacing plus compact mobile block padding | Pending browser screenshot |
| 2 | One restrained brand accent | Cobalt `--brand` | Pending |
| 3 | Avoid gradients | Flat canvas/nav surfaces | Pending |
| 4 | Avoid decorative blobs | No decorative background artwork | Pending |
| 5 | Readable text contrast | Ink/canvas and pale-on-midnight nav tokens | Pending |
| 6 | Clear heading hierarchy | H1/H2/H3 ink and negative tracking | Pending |
| 7 | Consistent control radii | 9px controls, 14px panels | Pending |
| 8 | Restrained elevation | Subtle metric shadow only | Pending |
| 9 | Align operational content | Native Streamlit columns/tables | Pending |
|10| Responsive narrow layout | 700px breakpoint | Pending |
|11| No emoji icon clutter | Single brand mark; page icon only | Pending |
|12| Avoid redundant cards | Metrics are the sole repeated card motif | Pending |
|13| Data-first tables | Search, pipeline, customer tables | Pending |
|14| Actions have clear emphasis | Primary cobalt buttons | Pending |
|15| Avoid fake chart decoration | Existing real metrics and charts only | Pending |
|16| Consistent navigation | Dark sidebar and radio hover state | Pending |
|17| Helpful empty states | Search/import/export empty state messages | Pending |
|18| Avoid dense unbroken copy | Captions and expanders for secondary details | Pending |
|19| Avoid hover-only information | All data/labels visible without hover | Pending |
|20| Visual QA over major pages | Dashboard/search/pipeline/import/customer/settings | Pending browser |

Status is intentionally pending: styling source is implemented, but no real-browser screenshots have yet been captured in this environment. Do not mark these checks complete without rendered inspection evidence.
