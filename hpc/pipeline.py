#!/usr/bin/env python3
"""
Peptide-molybdenum binding: leakage-safe pipeline.

Replaces best_model_oof.py, whose cross-validation was optimistic in three ways:
  - motifs were mined on the whole training set, then scored on held-out folds;
  - top-N features were ranked by models fitted on the whole training set;
  - XGBoost early-stopped on the very fold it was being scored on;
  - and it silently fell back to random KFold when the distance-aware helper
    was missing, which quietly invalidates the number it prints.

Here, everything that looks at the target happens inside the training part of a
fold. The validation fold is touched exactly once, to score it.

Two subcommands:

  build   compute the label-free feature table once and cache it
          (VHSE8, physicochemical, metal/spacing descriptors, and the full
          candidate motif matrix). None of this uses the target, so it is safe
          to do on all rows at once.

  oof     grouped out-of-fold validation. Per fold, and only on its training
          rows: mine motifs, rank and select features, fit with early stopping
          on an inner group-aware split. Then predict the held-out fold.

Usage:
  python pipeline.py build --train data.csv --out-dir features/
  python pipeline.py oof   --features features/ --target wash4 --top-n 200
"""

import argparse
import json
import os
import re
import sys
import time
from itertools import combinations

import numpy as np
import pandas as pd

# ----------------------------------------------------------------------
# Columns that must never become features.
# Y1 is exactly (wash1 > 0.7) and pep_ID encodes the train/test origin;
# both were accidentally used by the July logistic classifiers.
# ----------------------------------------------------------------------
LEAK_COLUMNS = {
    "pep_ID", "peptide", "total", "coam", "Y1", "Y2", "Y3",
    "wash1", "wash2", "wash3", "wash4",
    "tot_wash", "len_pep_12", "total>0",
    "R1_true", "R2_true", "h1_true", "h2_true", "h3_true",
    "Unnamed: 0", "Unnamed: 0.1", "Unnamed: 9",
}

VHSE8 = {
    "A": [0.15, -1.11, -1.35, -0.92, 0.02, -0.91, 0.36, -0.48],
    "R": [-1.47, 1.45, 1.24, 1.27, 1.55, 1.47, 1.30, 0.83],
    "N": [-0.99, 0.00, -0.37, 0.69, -0.55, 0.85, 0.73, -0.80],
    "D": [-1.15, 0.67, -0.41, -0.01, -2.68, 1.31, 0.03, 0.56],
    "C": [0.18, -1.67, -0.46, -0.21, 0.00, 1.20, -1.61, -0.19],
    "Q": [-0.96, 0.12, 0.18, 0.16, 0.09, 0.42, -0.20, -0.41],
    "E": [-1.18, 0.40, 0.10, 0.36, -2.16, -0.17, 0.91, 0.02],
    "G": [-0.20, -1.53, -2.63, 2.28, -0.53, -1.18, 2.01, -1.34],
    "H": [-0.43, -0.25, 0.37, 0.19, 0.51, 1.28, 0.93, 0.65],
    "I": [1.27, -0.14, 0.30, -1.80, 0.30, -1.61, -0.16, -0.13],
    "L": [1.36, 0.07, 0.26, -0.80, 0.22, -1.37, 0.08, -0.62],
    "K": [-1.17, 0.70, 0.70, 0.80, 1.64, 0.67, 1.63, 0.13],
    "M": [1.01, -0.53, 0.43, 0.00, 0.23, 0.10, -0.86, -0.68],
    "F": [1.52, 0.61, 0.96, -0.16, 0.25, 0.28, -1.33, -0.20],
    "P": [0.22, -0.17, -0.50, 0.05, -0.01, -1.34, -0.19, 3.56],
    "S": [-0.67, -0.86, -1.07, -0.41, -0.32, 0.27, -0.64, 0.11],
    "T": [-0.34, -0.51, -0.55, -1.06, 0.01, -0.01, -0.79, 0.39],
    "W": [1.50, 2.06, 1.79, 0.75, 0.75, -0.13, -1.06, -0.85],
    "Y": [0.61, 1.60, 1.17, 0.73, 0.53, 0.25, -0.96, -0.52],
    "V": [0.76, -0.92, 0.17, -1.91, 0.22, -1.40, -0.24, -0.03],
}

KD_HYDRO = {
    "A": 1.8, "R": -4.5, "N": -3.5, "D": -3.5, "C": 2.5,
    "Q": -3.5, "E": -3.5, "G": -0.4, "H": -3.2, "I": 4.5,
    "L": 3.8, "K": -3.9, "M": 1.9, "F": 2.8, "P": -1.6,
    "S": -0.8, "T": -0.7, "W": -0.9, "Y": -1.3, "V": 4.2,
}

AA_ORDER = list("ACDEFGHIKLMNPQRSTVWY")
AA_SET = set(VHSE8)
AROMATIC = set("FWY")
BASIC = set("KRH")
ACIDIC = set("DE")
COORD_CORE = set("HCDEY")
COORD_EXTENDED = set("HCDEYST")
POLAR = set("STNQHDEKR")
HYDROPHOBIC = set("AILMFWVYC")

MOTIF_WINDOWS = [(1, 1), (2, 3), (4, 6), (7, 8)]


# ======================================================================
# Label-free features
# ======================================================================
def encode_vhse8_flat(seq):
    seq = str(seq).strip().upper()
    arr = np.zeros((len(seq), 8), dtype=np.float32)
    for i, aa in enumerate(seq):
        if aa in VHSE8:
            arr[i] = VHSE8[aa]
    return arr.reshape(-1)


def physchem_features(seq):
    seq = str(seq).strip().upper()
    L = len(seq)
    counts = {aa: seq.count(aa) for aa in AA_SET}
    net_charge = counts["K"] + counts["R"] - counts["D"] - counts["E"] + 0.1 * counts["H"]
    hydro = [KD_HYDRO.get(aa, 0.0) for aa in seq]
    feats = {
        "len": L,
        "net_charge_sidechain": float(net_charge),
        "mean_hydro_kd": float(np.mean(hydro)),
        "std_hydro_kd": float(np.std(hydro)),
        "aromatic_count": float(sum(aa in AROMATIC for aa in seq)),
        "basic_count": float(sum(aa in BASIC for aa in seq)),
        "acidic_count": float(sum(aa in ACIDIC for aa in seq)),
        "coord_count": float(sum(aa in COORD_CORE for aa in seq)),
        "polar_frac": sum(aa in POLAR for aa in seq) / L,
        "hydrophobic_frac": sum(aa in HYDROPHOBIC for aa in seq) / L,
        "has_H": float(counts["H"] > 0),
        "has_C": float(counts["C"] > 0),
        "has_D": float(counts["D"] > 0),
        "has_E": float(counts["E"] > 0),
        "has_Y": float(counts["Y"] > 0),
    }
    for i in range(L):
        feats[f"coord_pos_{i + 1}"] = int(seq[i] in COORD_CORE)
    return feats


def _max_run(seq, group):
    best = cur = 0
    for aa in seq:
        cur = cur + 1 if aa in group else 0
        best = max(best, cur)
    return best


def _pairs_at(seq, a_set, b_set, d):
    return sum(1 for i in range(len(seq) - d) if seq[i] in a_set and seq[i + d] in b_set)


def _region_stats(seq, start, end, prefix):
    region = seq[start:end]
    if not region:
        return {}
    hydro = [KD_HYDRO.get(aa, 0.0) for aa in region]
    charge = (sum(aa in "KR" for aa in region) - sum(aa in "DE" for aa in region)
              + 0.1 * sum(aa == "H" for aa in region))
    return {
        f"{prefix}_mean_hydro": float(np.mean(hydro)),
        f"{prefix}_coord_core_count": float(sum(aa in COORD_CORE for aa in region)),
        f"{prefix}_coord_ext_count": float(sum(aa in COORD_EXTENDED for aa in region)),
        f"{prefix}_acidic_count": float(sum(aa in ACIDIC for aa in region)),
        f"{prefix}_basic_count": float(sum(aa in BASIC for aa in region)),
        f"{prefix}_hydrophobic_count": float(sum(aa in HYDROPHOBIC for aa in region)),
        f"{prefix}_charge_proxy": float(charge),
    }


SPECIFIC_PAIRS = [("H", "D"), ("H", "E"), ("H", "C"), ("C", "D"), ("C", "E"),
                  ("D", "E"), ("Y", "D"), ("Y", "E"), ("S", "D"), ("T", "D")]


def metal_motif_features(seq):
    """Unchanged from the notebook, so results stay comparable."""
    seq = str(seq).strip().upper()
    L = len(seq)
    f = {}
    for pos, aa in enumerate(seq, start=1):
        for ref in AA_ORDER:
            f[f"aa_pos{pos}_{ref}"] = int(aa == ref)
    for aa in AA_ORDER:
        f[f"count_{aa}"] = seq.count(aa)
        f[f"frac_{aa}"] = seq.count(aa) / L
    core = [i + 1 for i, aa in enumerate(seq) if aa in COORD_CORE]
    ext = [i + 1 for i, aa in enumerate(seq) if aa in COORD_EXTENDED]
    f["coord_core_count2"] = len(core)
    f["coord_ext_count2"] = len(ext)
    f["coord_core_frac"] = len(core) / L
    f["coord_ext_frac"] = len(ext) / L
    f["has_2plus_coord_core"] = int(len(core) >= 2)
    f["has_3plus_coord_core"] = int(len(core) >= 3)
    if core:
        f["coord_core_center"] = float(np.mean(core)) / L
        f["coord_core_min_pos"] = min(core) / L
        f["coord_core_max_pos"] = max(core) / L
        f["coord_core_span"] = (max(core) - min(core)) / L
    else:
        for k in ("coord_core_center", "coord_core_min_pos", "coord_core_max_pos", "coord_core_span"):
            f[k] = 0.0
    for d in range(1, L):
        f[f"coord_core_pair_dist_{d}"] = _pairs_at(seq, COORD_CORE, COORD_CORE, d)
        f[f"coord_ext_pair_dist_{d}"] = _pairs_at(seq, COORD_EXTENDED, COORD_EXTENDED, d)
        f[f"acidic_pair_dist_{d}"] = _pairs_at(seq, ACIDIC, ACIDIC, d)
        f[f"basic_acidic_pair_dist_{d}"] = (_pairs_at(seq, BASIC, ACIDIC, d)
                                            + _pairs_at(seq, ACIDIC, BASIC, d))
        f[f"hydrophobic_pair_dist_{d}"] = _pairs_at(seq, HYDROPHOBIC, HYDROPHOBIC, d)
    for a, b in SPECIFIC_PAIRS:
        for d in range(1, L):
            f[f"pair_{a}{b}_dist_{d}"] = _pairs_at(seq, {a}, {b}, d)
            f[f"pair_{b}{a}_dist_{d}"] = _pairs_at(seq, {b}, {a}, d)
    f.update(_region_stats(seq, 0, 4, "nterm_1_4"))
    f.update(_region_stats(seq, 4, 8, "middle_5_8"))
    f.update(_region_stats(seq, 8, 12, "cterm_9_12"))
    f["max_hydrophobic_run"] = _max_run(seq, HYDROPHOBIC)
    f["max_coord_ext_run"] = _max_run(seq, COORD_EXTENDED)
    f["max_acidic_run"] = _max_run(seq, ACIDIC)
    f["max_basic_run"] = _max_run(seq, BASIC)
    f["nterm_is_coord"] = int(seq[0] in COORD_EXTENDED)
    f["cterm_is_coord"] = int(seq[-1] in COORD_EXTENDED)
    f["nterm_is_acidic"] = int(seq[0] in ACIDIC)
    f["cterm_is_acidic"] = int(seq[-1] in ACIDIC)
    f["nterm_is_basic"] = int(seq[0] in BASIC)
    f["cterm_is_basic"] = int(seq[-1] in BASIC)
    return f


# ======================================================================
# Candidate temporal motifs
#
# Which rules a peptide contains depends only on its sequence, so the whole
# matrix can be built once. Only the CHOICE of rules uses the target, and that
# happens per fold, on training rows.
# ======================================================================
def sequence_events(seq):
    out = []
    for aa in str(seq).strip().upper():
        ev = [f"AA_{aa}"]
        if aa in COORD_CORE:
            ev.append("PROP_COORD")
        if aa in COORD_EXTENDED:
            ev.append("PROP_COORD_EXT")
        if aa in ACIDIC:
            ev.append("PROP_ACIDIC")
        if aa in BASIC:
            ev.append("PROP_BASIC")
        if aa in HYDROPHOBIC:
            ev.append("PROP_HYDROPHOBIC")
        if aa in POLAR:
            ev.append("PROP_POLAR")
        if aa in AROMATIC:
            ev.append("PROP_AROMATIC")
        out.append(ev)
    return out


def rules_in_sequence(seq):
    """The set of (event_a, event_b, window) rules a peptide contains."""
    events = sequence_events(seq)
    L = len(events)
    present = set()
    for i in range(L):
        for lo, hi in MOTIF_WINDOWS:
            for d in range(lo, hi + 1):
                j = i + d
                if j >= L:
                    continue
                for a in events[i]:
                    for b in events[j]:
                        present.add((a, b, lo, hi))
    return present


def build_motif_matrix(sequences, min_overall_support=0.02):
    """Binary peptide x rule matrix. Label-free, so computed on all rows.

    Deliberately two passes. Keeping one rule-set per peptide would hold tens of
    millions of tuples at 58k peptides, several GB, against a 30 GB job limit.
    Pass one only counts; pass two fills the columns that survived the cut.
    Recomputing the rules costs about twice the CPU and a fraction of the RAM.
    """
    seqs = [str(s).strip().upper() for s in sequences]
    n = len(seqs)

    counts = {}
    for seq in seqs:
        for rule in rules_in_sequence(seq):
            counts[rule] = counts.get(rule, 0) + 1

    keep = sorted(r for r, c in counts.items() if c / n >= min_overall_support)
    index = {r: k for k, r in enumerate(keep)}

    M = np.zeros((n, len(keep)), dtype=np.uint8)
    for i, seq in enumerate(seqs):
        for rule in rules_in_sequence(seq):
            k = index.get(rule)
            if k is not None:
                M[i, k] = 1

    names = [f"motif_{a}_to_{b}_d{lo}_{hi}" for a, b, lo, hi in keep]
    return M, names


def motif_score(hi_count, lo_count, n_hi, n_lo):
    """Score every motif by how differently it occurs in high- vs low-target peptides.

    hi_count[j] / lo_count[j] : how many peptides in each group contain motif j
    n_hi / n_lo               : size of each group

    Returns a float array of the same length as hi_count. Higher means more
    informative; the caller keeps the highest scorers. Ties are broken by order.

    The score is the absolute log odds ratio of containing the motif, high group
    versus low group, with the Haldane-Anscombe correction of +0.5 on every cell
    of the 2x2 table.

    Why not the support difference |support_hi - support_lo| that the July
    notebook used: it measures percentage points, so it favours motifs that are
    already common. A motif in 60% of high and 52% of low peptides scores 0.08,
    while one in 8% of high and 1% of low scores 0.07, even though the second is
    eight times enriched. The odds ratio scores them 0.32 and 2.15, which is the
    ordering we want.

    The +0.5 keeps the score finite when a motif is absent from one group, and
    the absolute value is taken because a motif concentrated in weak binders is
    as useful to the model as one concentrated in strong binders.

    Reliability is not this function's job: select_motifs() has already required
    a motif to reach min_support and min_count in at least one group, so a large
    ratio built on a handful of peptides cannot reach the ranking.
    """
    hi_count = np.asarray(hi_count, dtype=float)
    lo_count = np.asarray(lo_count, dtype=float)

    with_motif_hi = hi_count + 0.5
    without_motif_hi = (n_hi - hi_count) + 0.5
    with_motif_lo = lo_count + 0.5
    without_motif_lo = (n_lo - lo_count) + 0.5

    odds_ratio = ((with_motif_hi * without_motif_lo)
                  / (without_motif_hi * with_motif_lo))
    return np.abs(np.log(odds_ratio))


def select_motifs(M, y, train_idx, top_k, low_q=0.25, high_q=0.75,
                  min_support=0.05, min_count=10):
    """Choose motifs from the high/low contrast, on TRAIN ROWS ONLY.

    The quantile thresholds, the group membership and the ranking all come from
    `train_idx`. Nothing here may touch the validation fold.
    """
    yt = y[train_idx]
    lo_thr, hi_thr = np.quantile(yt, low_q), np.quantile(yt, high_q)
    hi_rows = train_idx[yt >= hi_thr]
    lo_rows = train_idx[yt <= lo_thr]
    if len(hi_rows) == 0 or len(lo_rows) == 0:
        return np.array([], dtype=int)

    hi_count = M[hi_rows].sum(axis=0).astype(float)
    lo_count = M[lo_rows].sum(axis=0).astype(float)
    n_hi, n_lo = len(hi_rows), len(lo_rows)

    # A motif must be reasonably common in at least one group, or its score is
    # noise however large it looks.
    eligible = (((hi_count / n_hi >= min_support) & (hi_count >= min_count))
                | ((lo_count / n_lo >= min_support) & (lo_count >= min_count)))

    score = np.asarray(motif_score(hi_count, lo_count, n_hi, n_lo), dtype=float)
    score = np.where(np.isfinite(score), score, -np.inf)
    score[~eligible] = -np.inf

    order = np.argsort(-score)
    chosen = [i for i in order if np.isfinite(score[i])][:top_k]
    return np.array(chosen, dtype=int)


# ======================================================================
# Distance-aware folds
# ======================================================================
class UnionFind:
    def __init__(self, n):
        self.p = np.arange(n)
        self.r = np.zeros(n, dtype=np.int8)

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.r[ra] < self.r[rb]:
            ra, rb = rb, ra
        self.p[rb] = ra
        if self.r[ra] == self.r[rb]:
            self.r[ra] += 1


def hamming_groups(sequences, max_mismatches):
    """Peptides within max_mismatches substitutions land in the same group."""
    seqs = [str(s).strip().upper() for s in sequences]
    lengths = {len(s) for s in seqs}
    if len(lengths) != 1:
        raise ValueError(f"all peptides must share one length, found {sorted(lengths)}")
    L = lengths.pop()
    n = len(seqs)
    uf = UnionFind(n)
    for radius in range(1, int(max_mismatches) + 1):
        for masked in combinations(range(L), radius):
            mask = set(masked)
            seen = {}
            for i, s in enumerate(seqs):
                key = "".join("*" if p in mask else c for p, c in enumerate(s))
                first = seen.get(key)
                if first is None:
                    seen[key] = i
                else:
                    uf.union(first, i)
    roots = np.array([uf.find(i) for i in range(n)])
    _, groups = np.unique(roots, return_inverse=True)
    return groups


# ======================================================================
# Models and metrics
# ======================================================================
def clip01(x):
    return np.clip(x, 0.0, 1.0)


def logit(p, eps=1e-6):
    p = np.clip(p, eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def expit(x):
    return 1.0 / (1.0 + np.exp(-x))


def sample_weights(df, target):
    """sqrt(read count) x retention signal, as in the notebook."""
    total = np.clip(df["total"].astype(float).values, 1.0, None) if "total" in df else np.ones(len(df))
    signal = df[target].astype(float).values if target in df else np.zeros(len(df))
    return np.sqrt(total) * np.clip(0.25 + signal, 0.05, None)


def evaluate(y_true, y_pred):
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    yt, yp = np.asarray(y_true, float), np.asarray(y_pred, float)
    return {
        "n": int(len(yt)),
        "RMSE": float(np.sqrt(mean_squared_error(yt, yp))),
        "MAE": float(mean_absolute_error(yt, yp)),
        "R2": float(r2_score(yt, yp)),
        "Pearson": float(pd.Series(yt).corr(pd.Series(yp))),
        "Spearman": float(pd.Series(yt).corr(pd.Series(yp), method="spearman")),
        "true_mean": float(yt.mean()),
        "pred_mean": float(yp.mean()),
        "under_prediction": float(yt.mean() - yp.mean()),
    }


def evaluate_tail(y_true, y_pred):
    """Slices chosen by TRUE value, as in ceiling_models_eluate.ipynb.

    Read these with care. Conditioning on a high true value guarantees negative
    R2 and apparent under-prediction even for a good model: the slice has little
    variance left, and any noise in the label means the selected points are
    biased upward (regression to the mean). A synthetic run with a known clean
    signal and overall R2 0.59 still gives -6.2 here. So this table measures the
    evaluation design as much as the model. Compare models with it; do not read
    the absolute numbers as a ceiling. Use evaluate_enrichment() for the
    decision-relevant question.
    """
    rows = [{"subset": "all", **evaluate(y_true, y_pred)}]
    for q, label in ((0.75, "top 25%"), (0.90, "top 10%"), (0.95, "top 5%")):
        thr = np.quantile(y_true, q)
        m = y_true >= thr
        if m.sum() >= 3:
            rows.append({"subset": label, **evaluate(y_true[m], y_pred[m])})
    return pd.DataFrame(rows)


def evaluate_enrichment(y_true, y_pred, ks=(50, 100, 200, 500), top_q=0.90):
    """Slices chosen by PREDICTED value: 'if I synthesise the k peptides the
    model likes best, how many are genuinely strong binders?'

    This is the question the thesis actually asks, and unlike evaluate_tail it
    is not inflated or deflated by selecting on the noisy label.
    """
    y_true = np.asarray(y_true, float)
    y_pred = np.asarray(y_pred, float)
    n = len(y_true)
    thr = np.quantile(y_true, top_q)
    order = np.argsort(-y_pred)
    base_rate = float((y_true >= thr).mean())
    rows = []
    for k in ks:
        if k > n:
            continue
        sel = order[:k]
        hits = int((y_true[sel] >= thr).sum())
        expected = base_rate * k
        rows.append({
            "k": int(k),
            "precision_at_k": hits / k,
            "hits": hits,
            "expected_by_chance": round(expected, 1),
            "enrichment": round(hits / expected, 2) if expected > 0 else float("nan"),
            "mean_true_in_topk": float(y_true[sel].mean()),
            "mean_true_overall": float(y_true.mean()),
        })
    return pd.DataFrame(rows)


def fit_model(kind, X_fit, y_fit, w_fit, X_stop, y_stop, w_stop, seed, n_jobs):
    """Early stopping uses X_stop, which is carved out of the TRAINING rows."""
    if kind == "xgb":
        from xgboost import XGBRegressor
        model = XGBRegressor(
            objective="reg:squarederror", eval_metric="rmse",
            n_estimators=5000, learning_rate=0.03, max_depth=4,
            subsample=0.9, colsample_bytree=0.9, reg_lambda=1.0,
            random_state=seed, n_jobs=n_jobs, early_stopping_rounds=50,
        )
        model.fit(X_fit, y_fit, sample_weight=w_fit,
                  eval_set=[(X_stop, y_stop)], sample_weight_eval_set=[w_stop],
                  verbose=False)
        return model, int(getattr(model, "best_iteration", -1))
    if kind == "rf":
        from sklearn.ensemble import RandomForestRegressor
        model = RandomForestRegressor(
            n_estimators=600, min_samples_leaf=2, max_features="sqrt",
            n_jobs=n_jobs, random_state=seed,
        )
        model.fit(X_fit, y_fit, sample_weight=w_fit)
        return model, -1
    raise ValueError(f"unknown model: {kind}")


# ======================================================================
# build
# ======================================================================
def cmd_build(args):
    t0 = time.time()
    os.makedirs(args.out_dir, exist_ok=True)
    df = pd.read_csv(args.train)
    if "peptide" not in df.columns:
        sys.exit("FATAL: no 'peptide' column")
    df = df.dropna(subset=["peptide"]).reset_index(drop=True)
    df["peptide"] = df["peptide"].astype(str).str.upper().str.strip()
    print(f"rows: {len(df):,}")

    print("VHSE8 ...")
    vhse = np.vstack(df["peptide"].apply(encode_vhse8_flat).values)
    L = len(df["peptide"].iloc[0])
    vhse_cols = [f"vhse_pos{p + 1}_d{d + 1}" for p in range(L) for d in range(8)]

    print("physicochemical ...")
    phys = pd.DataFrame(df["peptide"].apply(physchem_features).tolist())

    print("metal / spacing ...")
    metal = pd.DataFrame(df["peptide"].apply(metal_motif_features).tolist())

    print("candidate motifs ...")
    M, motif_names = build_motif_matrix(df["peptide"], args.min_motif_support)
    print(f"  candidate rules kept: {len(motif_names):,}")

    keep_meta = [c for c in ("pep_ID", "peptide", "total", "wash1", "wash2",
                             "wash3", "wash4", "coam", "Y1") if c in df.columns]
    features = pd.concat(
        [df[keep_meta].reset_index(drop=True),
         pd.DataFrame(vhse, columns=vhse_cols),
         phys, metal],
        axis=1,
    )
    features = features.loc[:, ~features.columns.duplicated()]

    print("hamming groups ...")
    groups = hamming_groups(df["peptide"], args.hamming_radius)
    print(f"  clusters at radius {args.hamming_radius}: {pd.Series(groups).nunique():,}")

    features.to_parquet(os.path.join(args.out_dir, "features.parquet"), index=False)
    np.savez_compressed(os.path.join(args.out_dir, "motifs.npz"),
                        matrix=M, names=np.array(motif_names), groups=groups)
    meta = {
        "source": os.path.abspath(args.train),
        "rows": int(len(df)),
        "peptide_length": int(L),
        "n_vhse": len(vhse_cols),
        "n_physchem": phys.shape[1],
        "n_metal": metal.shape[1],
        "n_candidate_motifs": len(motif_names),
        "hamming_radius": int(args.hamming_radius),
        "n_clusters": int(pd.Series(groups).nunique()),
        "min_motif_support": args.min_motif_support,
        "built_seconds": round(time.time() - t0, 1),
    }
    with open(os.path.join(args.out_dir, "build_meta.json"), "w") as fh:
        json.dump(meta, fh, indent=2)
    print(json.dumps(meta, indent=2))
    print(f"\nwrote {args.out_dir}  ({time.time() - t0:.0f}s)")


# ======================================================================
# oof
# ======================================================================
def cmd_oof(args):
    from sklearn.model_selection import GroupKFold, GroupShuffleSplit

    t0 = time.time()
    os.makedirs(args.out_dir, exist_ok=True)

    features = pd.read_parquet(os.path.join(args.features, "features.parquet"))
    cache = np.load(os.path.join(args.features, "motifs.npz"), allow_pickle=True)
    M, motif_names, groups = cache["matrix"], list(cache["names"]), cache["groups"]
    print(f"rows {len(features):,} | candidate motifs {M.shape[1]:,} "
          f"| clusters {pd.Series(groups).nunique():,}")

    if args.target not in features.columns:
        sys.exit(f"FATAL: target '{args.target}' not in the feature table")

    base_cols = [c for c in features.columns
                 if c not in LEAK_COLUMNS and pd.api.types.is_numeric_dtype(features[c])]

    # base_cols is built by excluding LEAK_COLUMNS, so testing it against LEAK_COLUMNS
    # again can never fail. The real risks are a name that differs only in case or
    # whitespace ("Y1 ", "pep_id"), and a new experimental column that nobody has
    # added to the list yet. Those arrive in predictable shapes: wash5, Y4, R3_true,
    # seq_R1_pred. No sequence-derived feature in this pipeline is named that way,
    # so refuse to train rather than silently learn from the answer.
    leak_normalised = {c.strip().lower() for c in LEAK_COLUMNS}
    suspicious = sorted(
        c for c in base_cols
        if c.strip().lower() in leak_normalised
        or re.fullmatch(r"(wash|y)\d+", c.strip().lower())
        or c.endswith(("_true", "_pred"))
    )
    if suspicious:
        sys.exit("FATAL: these columns look like experimental outcomes rather than "
                 "peptide descriptors, so training stopped. Add them to LEAK_COLUMNS, "
                 f"or rename them if they really are features: {suspicious}")
    print(f"base features: {len(base_cols):,}")

    X_base = features[base_cols].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    y = clip01(pd.to_numeric(features[args.target], errors="coerce").values)
    if np.isnan(y).any():
        sys.exit("FATAL: target has missing values")
    w = sample_weights(features, args.target)
    y_model = logit(y) if args.logit else y

    folds = list(GroupKFold(n_splits=args.folds).split(X_base, y, groups=groups))
    oof = np.zeros(len(y))
    rows = []

    for k, (train_idx, val_idx) in enumerate(folds, start=1):
        tk = time.time()

        # --- motifs, chosen on this fold's training rows only
        chosen = select_motifs(M, y, train_idx, args.motif_top_k)
        motif_block = pd.DataFrame(
            M[:, chosen], columns=[motif_names[i] for i in chosen], index=X_base.index
        ) if len(chosen) else pd.DataFrame(index=X_base.index)
        X_all = pd.concat([X_base, motif_block], axis=1)

        # --- inner split for early stopping, group-aware so near-duplicates
        #     cannot sit on both sides
        inner = GroupShuffleSplit(n_splits=1, test_size=args.inner_frac,
                                  random_state=args.seed + k)
        fit_rel, stop_rel = next(inner.split(train_idx, groups=groups[train_idx]))
        fit_idx, stop_idx = train_idx[fit_rel], train_idx[stop_rel]

        # --- rank features on the fitting rows only, then take top-N
        ranker, _ = fit_model(args.model, X_all.iloc[fit_idx], y_model[fit_idx], w[fit_idx],
                              X_all.iloc[stop_idx], y_model[stop_idx], w[stop_idx],
                              args.seed + k, args.n_jobs)
        importance = pd.Series(ranker.feature_importances_, index=X_all.columns)
        top = importance.sort_values(ascending=False).head(args.top_n).index.tolist()

        model, best_iter = fit_model(args.model, X_all.loc[X_all.index[fit_idx], top],
                                     y_model[fit_idx], w[fit_idx],
                                     X_all.loc[X_all.index[stop_idx], top],
                                     y_model[stop_idx], w[stop_idx],
                                     args.seed + 1000 + k, args.n_jobs)

        pred = model.predict(X_all.loc[X_all.index[val_idx], top])
        oof[val_idx] = clip01(expit(pred) if args.logit else pred)

        m = evaluate(y[val_idx], oof[val_idx])
        rows.append({"fold": k, "n_train": len(train_idx), "n_val": len(val_idx),
                     "n_motifs": len(chosen), "best_iter": best_iter,
                     "seconds": round(time.time() - tk, 1), **m})
        print(f"fold {k}: R2={m['R2']:.4f} Spearman={m['Spearman']:.4f} "
              f"motifs={len(chosen)} best_iter={best_iter} ({time.time() - tk:.0f}s)")

    overall = evaluate(y, oof)
    tail = evaluate_tail(y, oof)
    enrich = evaluate_enrichment(y, oof)

    print("\n=== nested OOF, pooled over folds ===")
    print(json.dumps(overall, indent=2))
    print("\n=== by slice of TRUE value (artefact-prone, see docstring) ===")
    print(tail.to_string(index=False))
    print("\n=== by slice of PREDICTED value: can it find strong binders? ===")
    print(enrich.to_string(index=False))

    # motif_top_k is part of the tag because every fold tends to hit it as a
    # ceiling, so it is a setting worth sweeping, and without it in the filename
    # two runs that differ only in that value would overwrite each other.
    tag = f"{args.model}_{args.target}_top{args.top_n}_m{args.motif_top_k}"
    pd.DataFrame(rows).to_csv(os.path.join(args.out_dir, f"{tag}_per_fold.csv"), index=False)
    tail.to_csv(os.path.join(args.out_dir, f"{tag}_by_slice.csv"), index=False)
    enrich.to_csv(os.path.join(args.out_dir, f"{tag}_enrichment.csv"), index=False)
    pd.DataFrame({
        "peptide": features["peptide"] if "peptide" in features else np.arange(len(y)),
        "group": groups,
        f"true_{args.target}": y,
        f"oof_{args.target}": oof,
        "residual": y - oof,
    }).to_csv(os.path.join(args.out_dir, f"{tag}_oof_predictions.csv"), index=False)

    with open(os.path.join(args.out_dir, f"{tag}_run.json"), "w") as fh:
        json.dump({
            "argv": sys.argv,
            "settings": vars(args),
            "overall": overall,
            "slurm_job": os.environ.get("SLURM_JOB_ID"),
            "seconds": round(time.time() - t0, 1),
        }, fh, indent=2, default=str)
    print(f"\nwrote {args.out_dir}  ({time.time() - t0:.0f}s)")


# ======================================================================
def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="cache the label-free feature table")
    b.add_argument("--train", required=True)
    b.add_argument("--out-dir", required=True)
    b.add_argument("--hamming-radius", type=int, default=4)
    b.add_argument("--min-motif-support", type=float, default=0.02)
    b.set_defaults(func=cmd_build)

    o = sub.add_parser("oof", help="grouped nested out-of-fold validation")
    o.add_argument("--features", required=True)
    o.add_argument("--out-dir", required=True)
    o.add_argument("--target", default="wash4")
    o.add_argument("--model", default="xgb", choices=["xgb", "rf"])
    o.add_argument("--folds", type=int, default=5)
    o.add_argument("--top-n", type=int, default=200)
    o.add_argument("--motif-top-k", type=int, default=300)
    o.add_argument("--inner-frac", type=float, default=0.15)
    o.add_argument("--logit", action="store_true")
    o.add_argument("--seed", type=int, default=42)
    o.add_argument("--n-jobs", type=int,
                   default=int(os.environ.get("SLURM_CPUS_PER_TASK", os.cpu_count() or 1)))
    o.set_defaults(func=cmd_oof)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
