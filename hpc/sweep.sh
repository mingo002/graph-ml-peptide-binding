#!/bin/bash
# Submit the nested-OOF sweep on Leonardo.
#
# Run from $WORK, after uploading pipeline.py and run_oof.slurm:
#   bash sweep.sh              submit the grid
#   DRY_RUN=1 bash sweep.sh    print the plan, submit nothing
#
# Every job goes to lrd_all_serial, which is not accounted, so the whole grid
# costs nothing from the IscrC_DOMBO26 budget. One job took 63 s on 58,579
# peptides, so the default grid is a few minutes of wall time plus queueing.
#
# Override any axis from the command line:
#   MOTIF_GRID="300 600" TARGETS=wash4 bash sweep.sh
#   TOPN_GRID="50 200 500" bash sweep.sh
#
# Results land in $OUT_DIR as <model>_<target>_top<N>_m<K>_*, so nothing
# overwrites anything. Summarise them afterwards with:
#   python collect_results.py results_oof

set -u

DRY_RUN="${DRY_RUN:-0}"
TARGETS="${TARGETS:-wash4 coam}"
MODELS="${MODELS:-xgb}"
TOPN_GRID="${TOPN_GRID:-200}"
MOTIF_GRID="${MOTIF_GRID:-150 300 600 1200}"

if [ ! -f run_oof.slurm ]; then
    echo "FATAL: run_oof.slurm not found. Run this from \$WORK." >&2
    exit 1
fi

# The motif knob only exists in the newer pipeline.py. Submitting the grid
# against an older copy would run every job at the default and silently
# produce identical results under different names.
if ! grep -q "motif-top-k" run_oof.slurm; then
    echo "FATAL: run_oof.slurm has no --motif-top-k. Re-upload hpc/run_oof.slurm." >&2
    exit 1
fi
if ! grep -q "_m{args.motif_top_k}" pipeline.py 2>/dev/null; then
    echo "FATAL: pipeline.py does not put motif_top_k in the output tag, so these" >&2
    echo "       runs would overwrite each other. Re-upload hpc/pipeline.py." >&2
    exit 1
fi

count=0
for target in $TARGETS; do
    for model in $MODELS; do
        for topn in $TOPN_GRID; do
            for motifs in $MOTIF_GRID; do
                count=$((count + 1))
                label="target=$target model=$model top-n=$topn motif-top-k=$motifs"
                exports="ALL,TARGET=$target,MODEL=$model,TOP_N=$topn,MOTIF_TOP_K=$motifs"

                if [ "$DRY_RUN" = "1" ]; then
                    echo "would submit  $label"
                else
                    jid=$(sbatch --parsable --export="$exports" run_oof.slurm)
                    echo "submitted $jid  $label"
                fi
            done
        done
    done
done

echo
echo "$count jobs"
if [ "$DRY_RUN" = "1" ]; then
    echo "dry run: nothing was submitted. Drop DRY_RUN=1 to submit."
else
    echo "watch with : squeue --me"
    echo "summarise  : python collect_results.py results_oof"
fi
