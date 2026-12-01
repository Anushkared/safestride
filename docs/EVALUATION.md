# SafeStride algorithm evaluation

Executed 30 analyses per configuration using the deterministic Juniper Library → Cedar Metro fixture and a 30% distance cap.
Scores, mapped indicators and example locations are illustrative. Timing is the median of local analysis calls.

| Weights | Preference | Distance | Walk estimate | Added time | Observed score | Δ vs shortest | Coverage | Confidence | Routes | Median time |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Day | Shortest | 1382 m | 18.1 min | +0.0 min | 46.04 | +0.00 | 90.1% | 82.9% | 3 | 7.84 ms |
| Day | Balanced | 1639 m | 21.5 min | +3.4 min | 90.55 | +44.51 | 100.0% | 92.0% | 3 | 6.62 ms |
| Day | Safety-prioritised | 1639 m | 21.5 min | +3.4 min | 90.55 | +44.51 | 100.0% | 92.0% | 3 | 6.09 ms |
| Night | Shortest | 1382 m | 18.1 min | +0.0 min | 41.30 | +0.00 | 84.2% | 77.5% | 3 | 6.50 ms |
| Night | Balanced | 1639 m | 21.5 min | +3.4 min | 92.33 | +51.03 | 100.0% | 92.0% | 3 | 6.35 ms |
| Night | Safety-prioritised | 1639 m | 21.5 min | +3.4 min | 92.33 | +51.03 | 100.0% | 92.0% | 3 | 6.38 ms |

Graph path costs use lighting, infrastructure and other available segment evidence. Confidence and shared evidence also affect route-level ranking.
This fixture evaluates deterministic behaviour and weight sensitivity. It does not estimate real-world safety outcomes.
