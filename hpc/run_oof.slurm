#!/bin/bash
# Nested out-of-fold validation. Free partition, no budget used.
# Submit from $WORK:  sbatch run_oof.slurm
# Override on the command line, e.g.:
#   sbatch --export=ALL,TARGET=coam,TOP_N=50 run_oof.slurm
#   sbatch --export=ALL,MOTIF_TOP_K=600 run_oof.slurm
#
# Output files are named <model>_<target>_top<TOP_N>_m<MOTIF_TOP_K>_*, so runs
# that differ in any of those settings sit side by side instead of overwriting.

#SBATCH --job-name=oof
#SBATCH --output=oof.%j.out
#SBATCH --error=oof.%j.err
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=30000
#SBATCH --time=04:00:00
#SBATCH --partition=lrd_all_serial
#SBATCH --account=IscrC_DOMBO26

set -u
echo "started: $(date)   job: $SLURM_JOB_ID"

module purge
module load profile/deeplrn
module load cineca-ai/4.3.0

export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK

FEATURES="${FEATURES:-${WORK}/features_cf20_cf200}"
OUT_DIR="${OUT_DIR:-${WORK}/results_oof}"
TARGET="${TARGET:-wash4}"
MODEL="${MODEL:-xgb}"
TOP_N="${TOP_N:-200}"
FOLDS="${FOLDS:-5}"
MOTIF_TOP_K="${MOTIF_TOP_K:-300}"

echo "features: $FEATURES"
echo "target  : $TARGET   model: $MODEL   top-n: $TOP_N   folds: $FOLDS   motif-top-k: $MOTIF_TOP_K"

python pipeline.py oof \
    --features "$FEATURES" \
    --out-dir "$OUT_DIR" \
    --target "$TARGET" \
    --model "$MODEL" \
    --top-n "$TOP_N" \
    --folds "$FOLDS" \
    --motif-top-k "$MOTIF_TOP_K" \
    --logit

status=$?
echo "finished: $(date)  exit=$status"
exit $status
