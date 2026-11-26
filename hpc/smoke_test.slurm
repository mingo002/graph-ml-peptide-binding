#!/bin/bash
# Smoke test on the free serial partition.
# lrd_all_serial is NOT accounted: this job costs zero budget.
# Limits there: max 8 cores, 30 GB, 4 hours.
#
# Submit with:  sbatch smoke_test.slurm

#SBATCH --job-name=smoke
#SBATCH --output=smoke.%j.out
#SBATCH --error=smoke.%j.err
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=30000
#SBATCH --time=00:20:00
#SBATCH --partition=lrd_all_serial
#SBATCH --account=IscrC_DOMBO26

echo "started: $(date)"

module purge
module load profile/deeplrn

# Pick the newest cineca-ai module rather than hard-coding a version.
AI_MODULE=$(module -t avail cineca-ai 2>&1 | grep -E '^cineca-ai/' | sort -V | tail -1)

if [ -n "$AI_MODULE" ]; then
    echo "loading: $AI_MODULE"
    module load "$AI_MODULE"
else
    echo "WARNING: no cineca-ai module found. Available:"
    module -t avail cineca-ai 2>&1 | head -20
fi

echo "--- modules loaded"
module list 2>&1
echo "--- python: $(which python)"

export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK

python smoke_test.py
status=$?

echo "finished: $(date)  exit=$status"
exit $status
