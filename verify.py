"""Recalculate the reported benchmark and leave-one-night-out IR scores offline."""
import csv
import math
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parent


def rows(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def evaluate(records, model):
    errors = [float(r[model]) - float(r["observed_500nm"]) for r in records]
    return mean(map(abs, errors)), math.sqrt(mean(e*e for e in errors))


def forecast():
    data = rows("validation.csv")
    chile = [r for r in data if r["simple_log"]]
    assert len(chile) == 1302
    assert len({(r["site"], r["issued_utc"], r["observed_utc"]) for r in chile}) == len(chile)
    print("Chile | hourly MAE and RMSE in arcseconds")
    for model in ["site_median", "simple_scaled", "simple_log", "v5", "v6"]:
        mae, rmse = evaluate(chile, model)
        print(f"{model:15} {mae:.4f}  {rmse:.4f}")
    for name in ["single", "stitched"]:
        mk = [r for r in data if r["site"] == "Maunakea" and r["archive"] == name]
        print(f"Maunakea {name} | {len(mk)} hours")
        for m in ["v5", "v6"]:
            print(m, "MAE %.4f, RMSE %.4f" % evaluate(mk, m))
    blocks = defaultdict(list)
    for r in chile:
        y = float(r["observed_500nm"])
        blocks[r["issued_utc"]].append(abs(float(r["simple_log"])-y)-abs(float(r["v6"])-y))
    groups = [(sum(v), len(v)) for v in blocks.values()]
    assert len(groups) == 25
    rng = random.Random(42)
    draws = []
    for _ in range(10000):
        sums, counts = zip(*rng.choices(groups, k=len(groups)))
        draws.append(sum(sums) / sum(counts))
    draws.sort()
    print("MAE reduction vs simple_log, 95%% bootstrap interval %.4f to %.4f" %
          (draws[249], draws[9749]))
    for m in ["v5", "v6"]:
        positive = [r for r in chile if float(r["observed_500nm"]) > 1.5]
        hits = sum(float(r[m]) > 1.5 for r in positive)
        print(m, hits, "hits of", len(positive), "and",
              sum(float(r[m]) > 1.5 for r in chile)-hits, "false alarms")


def wavelength():
    visible = rows("visible.csv")
    for k in ["abs_error_minus_0.20", "abs_error_held_out"]:
        print("Visible |", k, round(mean(float(r[k]) for r in visible), 4))
    bands = (742, 850)
    samples = defaultdict(lambda: defaultdict(list))
    for row in rows("infrared.csv"):
        for b in bands:
            ratio = float(row[f"FWHM{b}_arcsec"]) / float(row["FWHM500_arcsec"])
            samples[row["utc"][:10]][row["exposure"], b].append(ratio)
    assert len(samples) == 4 and sum(map(len, samples.values())) == 18
    def night(d, b):
        return [median(v) for (_, band), v in samples[d].items() if band == b]

    def fit(exclude=None):
        xy = [(math.log(b/500), math.log(mean(night(d,b))))
              for d in samples if d != exclude for b in bands]
        return sum(x*y for x,y in xy)/sum(x*x for x,y in xy)

    print(f"IR exponent {fit():.6f}")
    for b in bands:
        print(b, "nm | mean observed ratio %.4f" % mean(mean(night(d,b)) for d in samples))
        for name, fixed in [("Kolmogorov", -.2), ("visible fit", -.39510894), ("held out", None)]:
            errors = []
            for d in samples:
                prediction = (b/500)**(fixed if fixed is not None else fit(d))
                errors.append(mean(abs(x-prediction) for x in night(d,b)))
            print(f"{name:12} ratio MAE {mean(errors):.4f}")


if __name__ == "__main__":
    forecast()
    wavelength()
