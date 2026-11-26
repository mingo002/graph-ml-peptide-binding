#!/usr/bin/env python3
"""Measure Spearman correlations between peptide features and coam."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr


DEFAULT_DROP_COLS = {
    "pep_ID",
    "peptide",
    "total",
    "wash1",
    "wash2",
    "wash3",
    "wash4",
    "coam",
    "Y1",
    "Y2",
    "Y3",
    "Unnamed: 0",
    "Unnamed: 9",
    "tot_wash",
    "len_pep_12",
    "total>0",
    "R1_true",
    "R2_true",
    "h1_true",
    "h2_true",
    "h3_true",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Rank numeric peptide features by Spearman correlation coefficient "
            "against the coam target."
        )
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("notebook_cache/peptide_features_train.parquet"),
        help="Input parquet feature table.",
    )
    parser.add_argument(
        "--target",
        default="coam",
        help="Target column to correlate against.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("notebook_cache/spearman_coam_feature_correlations.csv"),
        help="Output CSV path.",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=30,
        help="Number of strongest absolute correlations to print.",
    )
    return parser.parse_args()


def candidate_feature_columns(df: pd.DataFrame, target: str) -> list[str]:
    drop_cols = set(DEFAULT_DROP_COLS)
    drop_cols.add(target)

    numeric_cols = df.select_dtypes(include=[np.number]).columns
    return [col for col in numeric_cols if col not in drop_cols]


def spearman_feature_table(
    df: pd.DataFrame, feature_cols: list[str], target: str
) -> pd.DataFrame:
    y = df[target]
    rows = []

    for feature in feature_cols:
        pair = df[[feature, target]].dropna()
        n = len(pair)
        if n < 2 or pair[feature].nunique(dropna=True) < 2 or pair[target].nunique(dropna=True) < 2:
            rho = np.nan
            p_value = np.nan
        else:
            rho, p_value = spearmanr(pair[feature], pair[target])

        rows.append(
            {
                "feature": feature,
                "spearman_rho": rho,
                "abs_spearman_rho": abs(rho) if pd.notna(rho) else np.nan,
                "p_value": p_value,
                "n": n,
                "feature_missing": int(df[feature].isna().sum()),
                "target_missing": int(y.isna().sum()),
                "feature_unique": int(df[feature].nunique(dropna=True)),
            }
        )

    out = pd.DataFrame(rows)
    return out.sort_values(
        ["abs_spearman_rho", "spearman_rho", "feature"],
        ascending=[False, False, True],
        na_position="last",
    ).reset_index(drop=True)


def main() -> None:
    args = parse_args()

    df = pd.read_parquet(args.input)
    if args.target not in df.columns:
        raise KeyError(f"Target column {args.target!r} was not found in {args.input}")

    feature_cols = candidate_feature_columns(df, args.target)
    if not feature_cols:
        raise ValueError("No numeric feature columns were found after excluding metadata/targets.")

    result = spearman_feature_table(df, feature_cols, args.target)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.output, index=False)

    print(f"Input: {args.input}")
    print(f"Rows: {len(df):,}")
    print(f"Numeric feature columns tested: {len(feature_cols):,}")
    print(f"Output: {args.output}")
    print()
    print(f"Top {min(args.top, len(result))} features by absolute Spearman rho:")
    print(
        result.head(args.top)[
            ["feature", "spearman_rho", "abs_spearman_rho", "p_value", "n", "feature_unique"]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
