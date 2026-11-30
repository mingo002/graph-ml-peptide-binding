#!/bin/bash
# Build the label-free feature cache once. Free partition, no budget used.
# Submit from $WORK:  sbatch build_features.slurm

#SBATCH --job-name=build_feat
#SBATCH --output=build_feat.%j.out
#SBATCH --error=build_feat.%j.err
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=30000
#SBATCH --time=03:00:00
#SBATCH --partition=lrd_all_serial
#SBATCH --account=IscrC_DOMBO26

set -u
echo "started: $(date)   job: $SLURM_JOB_ID"

module purge
module load profile/deeplrn
module load cineca-ai/4.3.0

export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK

# Change TRAIN_CSV when the supervisor confirms the count filter.
TRAIN_CSV="${WORK}/pep_nolog_sum_cf20_cf200_train.csv"
OUT_DIR="${WORK}/features_cf20_cf200"

echo "train : $TRAIN_CSV"
echo "out   : $OUT_DIR"

python pipeline.py build \
    --train "$TRAIN_CSV" \
    --out-dir "$OUT_DIR" \
    --hamming-radius 4 \
    --min-motif-support 0.02

status=$?
echo "finished: $(date)  exit=$status"
exit $status
