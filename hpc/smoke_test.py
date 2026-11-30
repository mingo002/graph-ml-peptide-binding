#!/usr/bin/env python3
"""
Leonardo smoke test.

Proves the chain works before any real compute is spent:
  1. the Python environment has the libraries the thesis needs
  2. the feature parquet is readable from $WORK
  3. a small XGBoost actually trains and scores
  4. the job can write its output back to disk

Runs in a couple of minutes on 8 cores. The R2 it prints is NOT a result:
it uses a random split, not the Hamming-separated split. It only proves
the pipeline runs.
"""

import os
import socket
import sys
import time

print("=" * 60)
print("ENVIRONMENT")
print("=" * 60)
print("host        :", socket.gethostname())
print("python      :", sys.version.split()[0])
print("cwd         :", os.getcwd())
print("slurm job   :", os.environ.get("SLURM_JOB_ID", "not under slurm"))
print("cpus        :", os.environ.get("SLURM_CPUS_PER_TASK", os.cpu_count()))
print("partition   :", os.environ.get("SLURM_JOB_PARTITION", "-"))

print("\nlibraries:")
missing = []
for name in ("numpy", "pandas", "pyarrow", "sklearn", "xgboost", "torch"):
    try:
        mod = __import__(name)
        print(f"  {name:10s} {getattr(mod, '__version__', 'unknown')}")
    except ImportError:
        print(f"  {name:10s} MISSING")
        missing.append(name)

for hard in ("numpy", "pandas", "pyarrow"):
    if hard in missing:
        sys.exit(f"\nFATAL: {hard} is missing; load a different module and retry.")

import numpy as np
import pandas as pd

# ----------------------------------------------------------------------
# Data
# ----------------------------------------------------------------------
print("\n" + "=" * 60)
print("DATA")
print("=" * 60)

work = os.environ.get("WORK", "/leonardo_work/IscrC_DOMBO26")
train_path = os.path.join(work, "peptide_features_train.parquet")
print("reading:", train_path)

if not os.path.exists(train_path):
    sys.exit(f"FATAL: not found. Upload it to {work} first.")

t0 = time.time()
df = pd.read_parquet(train_path)
print(f"shape  : {df.shape[0]:,} rows x {df.shape[1]:,} columns  ({time.time() - t0:.1f}s)")

TARGET = "wash4"
# Taken from pipeline.py so the two lists cannot drift apart: a second hand-typed
# copy of this set is what invalidated the July classifiers. Y1 and pep_ID are in
# it on purpose, Y1 being wash1 > 0.7 and pep_ID having a different range in train
# and test. pipeline.py sits next to this file in $WORK, and it is imported only
# here, after the numpy/pandas check above, so a missing library still reports
# cleanly rather than dying on the import.
try:
    from pipeline import LEAK_COLUMNS as EXCLUDE
    print("exclusions: imported from pipeline.py")
except Exception as exc:                                   # pragma: no cover
    print(f"exclusions: pipeline.py not importable ({exc}); using the local copy")
    EXCLUDE = {
        "pep_ID", "peptide", "total", "coam", "Y1", "Y2", "Y3",
        "wash1", "wash2", "wash3", "wash4",
        "Unnamed: 0", "Unnamed: 0.1", "Unnamed: 9",
        "tot_wash", "len_pep_12", "total>0",
        "R1_true", "R2_true", "h1_true", "h2_true", "h3_true",
    }

if TARGET not in df.columns:
    sys.exit(f"FATAL: no '{TARGET}' column. Columns start: {list(df.columns)[:12]}")

features = [c for c in df.select_dtypes(include=[np.number]).columns if c not in EXCLUDE]
print(f"target : {TARGET}")
print(f"usable features: {len(features):,}")

y = pd.to_numeric(df[TARGET], errors="coerce")
keep = y.notna()
X = df.loc[keep, features].replace([np.inf, -np.inf], np.nan).fillna(0.0)
y = y[keep]
print(f"after dropping missing target: {len(y):,} rows")

# ----------------------------------------------------------------------
# Train
# ----------------------------------------------------------------------
print("\n" + "=" * 60)
print("TRAINING (random split - NOT a thesis result)")
print("=" * 60)

if "sklearn" in missing:
    sys.exit("FATAL: scikit-learn missing, cannot run the training check.")

from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score

X_tr, X_va, y_tr, y_va = train_test_split(X, y, test_size=0.2, random_state=42)
n_jobs = int(os.environ.get("SLURM_CPUS_PER_TASK", os.cpu_count() or 1))

if "xgboost" not in missing:
    from xgboost import XGBRegressor
    model = XGBRegressor(
        n_estimators=200,
        learning_rate=0.05,
        max_depth=4,
        subsample=0.9,
        colsample_bytree=0.9,
        n_jobs=n_jobs,
        random_state=42,
    )
    label = "XGBoost"
else:
    from sklearn.ensemble import HistGradientBoostingRegressor
    model = HistGradientBoostingRegressor(max_iter=200, random_state=42)
    label = "HistGradientBoosting (xgboost missing)"

t0 = time.time()
model.fit(X_tr, y_tr)
fit_s = time.time() - t0
r2 = r2_score(y_va, model.predict(X_va))

print(f"model     : {label}")
print(f"fit time  : {fit_s:.1f}s on {n_jobs} cores")
print(f"R2        : {r2:.4f}   <- sanity only, random split")

# ----------------------------------------------------------------------
# Write
# ----------------------------------------------------------------------
print("\n" + "=" * 60)
print("WRITE CHECK")
print("=" * 60)

out = pd.DataFrame([{
    "host": socket.gethostname(),
    "job_id": os.environ.get("SLURM_JOB_ID", ""),
    "rows": len(y),
    "features": len(features),
    "model": label,
    "fit_seconds": round(fit_s, 1),
    "r2_random_split": round(float(r2), 4),
}])
out_path = os.path.join(work, "smoke_test_result.csv")
out.to_csv(out_path, index=False)
print("wrote:", out_path)

print("\nSMOKE TEST PASSED")
if missing:
    print("missing libraries to sort out before real runs:", ", ".join(missing))
