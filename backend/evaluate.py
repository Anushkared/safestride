import argparse
import statistics
from pathlib import Path
from time import perf_counter

from app import create_app
from app.services.demo import PLACES
from app.services.routes import analyse


def evaluate(repeats=30):
    app = create_app(dict(DEMO_MODE=True, TESTING=True, SECRET_KEY="evaluation-only",
                          SQLALCHEMY_DATABASE_URI="sqlite:///:memory:"))
    rows = []
    with app.app_context():
        for night in (False, True):
            for label, preference in (("Shortest", 0), ("Balanced", .5), ("Safety-prioritised", 1)):
                samples = []
                for _ in range(repeats):
                    start = perf_counter()
                    result = analyse(PLACES[0], PLACES[1], dict(night_mode=night, safety_preference=preference, max_detour=30), None)
                    samples.append((perf_counter() - start) * 1000)
                first = result["routes"][0]
                baseline = min(result["routes"], key=lambda r: r["distance_m"])
                rows.append((night,label,first,baseline,len(result["routes"]),statistics.median(samples)))
    return rows


def report(rows, repeats):
    lines = [
        "# SafeStride algorithm evaluation",
        "",
        f"Executed {repeats} analyses per configuration using the deterministic Juniper Library → Cedar Metro fixture and a 30% distance cap.",
        "Scores, mapped indicators and example locations are illustrative. Timing is the median of local analysis calls.",
        "",
        "| Weights | Preference | Distance | Walk estimate | Added time | Observed score | Δ vs shortest | Coverage | Confidence | Routes | Median time |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for night, label, first, shortest, count, timing in rows:
        result = first["observed_score"]
        lines.append(f"| {'Night' if night else 'Day'} | {label} | {first['distance_m']:.0f} m | "
                     f"{first['duration_s']/60:.1f} min | {first['additional_time_s']/60:+.1f} min | "
                     f"{result:.2f} | {result-shortest['observed_score']:+.2f} | "
                     f"{first['data_coverage']:.1%} | {first['confidence']:.1%} | {count} | {timing:.2f} ms |")
    lines += ["", "Graph path costs use lighting, infrastructure and other available segment evidence. Confidence and shared evidence also affect route-level ranking.",
              "This fixture evaluates deterministic behaviour and weight sensitivity. It does not estimate real-world safety outcomes."]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument("--repeats", type=int, default=30, choices=range(1,201), metavar="1–200")
    args = parser.parse_args()
    output = report(evaluate(args.repeats), args.repeats)
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        print(output)

