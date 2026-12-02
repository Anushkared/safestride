# Safety evidence and routing

Each factor is 0–100 with a separate coverage and reliability in 0–1. Unavailable values are null with zero effective weight. Weights are validated for completeness and a sum of one.

| Indicator | Day | Night | Real mode normalisation |
|---|---:|---:|---|
| Street lighting | 25% | 40% | Share of matched, known route length with `lit=yes`. We keep `lit=no` and unknown lengths distinct. Nearby lamps are informational. |
| Historical incidents | 25% | 20% | Verified records observed within 75 m, weighted with a 180-day half-life. Score starts at 100 and deducts 18 per unit of decayed exposure, capped at 100. With unknown dataset completeness, only positive matches contribute, at 25% coverage and 0.65 reliability. |
| Pedestrian infrastructure | 20% | 15% | Weighted lengths of matched segments. Footways and designated paths use 90, mapped sidewalks 78, no sidewalk 32, steps 38, residential-class proxy 52, main-road proxy 37. Mapped loose surfaces deduct 15. Crossings and steps are shown separately. |
| Emergency proximity | 15% | 20% | Length-weighted midpoint proximity within 250 m. Score falls from 100 by one point per four metres. Other length stays unknown. |
| Crowd activity | 10% | 3% | The factor remains unscored in real mode. Melbourne sensor readings cover limited points and times and appear as context. |
| Weather | 5% | 2% | Rain, heat, cold, wind, visibility and severe weather penalties, clamped to 0–100. Shared area weather does not differentiate routes. |

For mapped routes, geometry is projected into approximate local metres and analysed in 24 m segments using three sample positions and an 11 m tolerance. Competing matches retain agreeing tags. Local graph edge tags are used directly where they give at least as much coverage. OpenStreetMap reliability is 0.87 for lighting, 0.76 for infrastructure and 0.74 for facility proximity. Stale Overpass data uses 60% of its original reliability. Weather reliability is 0.8 fresh and 0.45 stale.

```text
effective = configured weight × data coverage × reliability
observed = sum(effective × indicator score) / sum(effective)
confidence = sum(effective)
coverage = sum(configured weight × data coverage)
ranking = observed × confidence
```

A zero denominator yields a null score. Below 50% confidence the classification is Insufficient data. At 50% or higher, 60 points is the moderate threshold. High additionally needs at least 80 points and 70% confidence. In Night Safety Mode high also needs 65% lighting coverage. These are configurable heuristics.

The website displays overall route scores, adjusted rankings, and shared comparison scores on a 0–79 point scale. It multiplies the API score by 79/100 and rounds for display. Classification, ordering, confidence, and coverage use the original backend values.

```mermaid
flowchart TD
    Input[Endpoints, time and preferences] --> Base[Get shortest walking baseline]
    Base --> Cand[Generate local graph paths or provider alternatives]
    Cand --> Factors[Length-weighted evidence and independent factors]
    Factors --> Weights[Apply day or night weights and reliability]
    Weights --> Scores[Observed score, coverage and confidence]
    Scores --> Compare[Compare using minimum shared effective weights]
    Compare --> Cap[Apply distance cap and rank eligible candidates]
    Cap --> Output[Routes, explanations and evidence gaps]
```

NetworkX Dijkstra computes baseline length. Up to 35 simple alternatives are considered in increasing weighted cost, bounded by the user's distance cap. At preference zero, edge cost equals distance. Otherwise, cost is distance multiplied by `1 + lambda × (1 − segment score / 100 + 0.25 × (1 − confidence))`. When segment confidence is below 0.10 or the score is absent, use a separate 0.55 penalty inside the parentheses. Lambda maps 0, 0.5 and 1 to 0, 1 and 3. The candidate strategy uses returned pedestrian geometries from OpenRouteService or Valhalla and filters highly overlapping alternatives. The Valhalla baseline is shortest among the returned candidates.

Candidate comparisons use the minimum effective weight per factor shared by all eligible routes. At least 0.5 shared weight is required before safety changes rankings. Candidate utility combines baseline-relative distance with the shared score times shared effective weight. Outside-cap provider routes may remain visible with an explicit label. Network searches are bounded heuristics. See the [executed fixture evaluation](EVALUATION.md).

