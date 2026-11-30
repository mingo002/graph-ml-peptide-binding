#!/usr/bin/env python3
"""Summarise a directory of OOF runs into one comparison table.

Reads every <tag>_run.json written by `pipeline.py oof`, pairs it with the
matching <tag>_per_fold.csv, and reports the pooled metrics plus the spread
across folds. The spread matters: an R2 of 0.26 from folds at 0.24-0.28 is a
different claim from the same 0.26 from folds at 0.05-0.50.

Standard library only, and deliberately free of syntax newer than Python 3.6,
because the Leonardo login nodes carry an old system interpreter and call it
python3 rather than python. So this works with no modules loaded:

    python3 collect_results.py results_oof
    python3 collect_results.py results_oof --sort Spearman --csv summary.csv

If that interpreter is older still, load the usual module first and the command
becomes `python ...`:

    module load profile/deeplrn && module load cineca-ai/4.3.0
"""

import argparse
import csv
import glob
import json
import os
import statistics
import sys

COLUMNS = [
    ("target", "target"), ("model", "model"), ("top_n", "top-n"),
    ("motif_top_k", "motifs"), ("folds", "folds"), ("R2", "R2"),
    ("R2_sd", "R2 sd"), ("R2_min", "R2 min"), ("R2_max", "R2 max"),
    ("Pearson", "Pearson"), ("Spearman", "Spearman"), ("RMSE", "RMSE"),
    ("seconds", "secs"), ("slurm_job", "job"),
]
FLOATS = {"R2", "R2_sd", "R2_min", "R2_max", "Pearson", "Spearman", "RMSE"}


def read_run(path):
    with open(path, encoding="utf-8") as fh:
        run = json.load(fh)
    settings = run.get("settings", {})
    overall = run.get("overall", {})

    row = {
        "tag": os.path.basename(path)[: -len("_run.json")],
        "target": settings.get("target", "?"),
        "model": settings.get("model", "?"),
        "top_n": settings.get("top_n", ""),
        "motif_top_k": settings.get("motif_top_k", ""),
        "folds": settings.get("folds", ""),
        "seconds": round(run.get("seconds", 0)),
        "slurm_job": run.get("slurm_job") or "-",
    }
    for key in ("R2", "Pearson", "Spearman", "RMSE", "MAE", "n"):
        row[key] = overall.get(key, float("nan"))

    fold_path = path.replace("_run.json", "_per_fold.csv")
    fold_r2 = []
    if os.path.exists(fold_path):
        with open(fold_path, encoding="utf-8", newline="") as fh:
            for rec in csv.DictReader(fh):
                try:
                    fold_r2.append(float(rec["R2"]))
                except (KeyError, TypeError, ValueError):
                    pass
    if fold_r2:
        row["R2_min"] = min(fold_r2)
        row["R2_max"] = max(fold_r2)
        row["R2_sd"] = statistics.stdev(fold_r2) if len(fold_r2) > 1 else 0.0
    else:
        row["R2_min"] = row["R2_max"] = row["R2_sd"] = float("nan")
    return row


def fmt(value, key):
    if isinstance(value, float):
        if value != value:                       # NaN
            return "-"
        return f"{value:.4f}" if key in FLOATS else f"{value:g}"
    return str(value)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results_dir")
    ap.add_argument("--sort", default="R2",
                    help="metric to rank by, highest first (default R2)")
    ap.add_argument("--csv", default=None,
                    help="also write the table here (default <results_dir>/sweep_summary.csv)")
    args = ap.parse_args()

    paths = sorted(glob.glob(os.path.join(args.results_dir, "*_run.json")))
    if not paths:
        sys.exit(f"no *_run.json found in {args.results_dir}")

    rows = [read_run(p) for p in paths]
    rows.sort(key=lambda r: (r.get(args.sort) != r.get(args.sort),   # NaN last
                             -(r.get(args.sort) or 0)))

    keys = [k for k, _ in COLUMNS]
    heads = [h for _, h in COLUMNS]
    table = [[fmt(r.get(k, ""), k) for k in keys] for r in rows]
    widths = [max(len(h), *(len(r[i]) for r in table)) for i, h in enumerate(heads)]

    print(f"{len(rows)} run(s) in {args.results_dir}, ranked by {args.sort}\n")
    print("  ".join(h.rjust(w) for h, w in zip(heads, widths)))
    print("  ".join("-" * w for w in widths))
    for r in table:
        print("  ".join(c.rjust(w) for c, w in zip(r, widths)))

    best = rows[0]
    print(f"\nbest by {args.sort}: {best['tag']}")
    print(f"  R2 {fmt(best['R2'], 'R2')}  "
          f"folds {fmt(best['R2_min'], 'R2_min')}-{fmt(best['R2_max'], 'R2_max')}  "
          f"sd {fmt(best['R2_sd'], 'R2_sd')}")

    hit_ceiling = [r for r in rows
                   if r["motif_top_k"] == max(
                       (x["motif_top_k"] for x in rows if isinstance(x["motif_top_k"], int)),
                       default=None)]
    if len(rows) > 1 and hit_ceiling and hit_ceiling[0] is rows[0]:
        print("  note: the best run uses the largest motif-top-k in the sweep, so the "
              "ceiling may still be binding. Consider extending the grid upward.")

    out = args.csv or os.path.join(args.results_dir, "sweep_summary.csv")
    with open(out, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["tag"] + keys + ["MAE", "n"])
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r.get(k, "") for k in ["tag"] + keys + ["MAE", "n"]})
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
