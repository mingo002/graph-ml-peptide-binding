# Where your thesis stands — recap of 22-26 November 2026

This is a scratch file, not part of the project. If you want to keep it, copy it into `docs/`.

---

## 1. The short version

You came back after four months away. We found where you had stopped, found work you
had lost, fixed a bug that invalidated some results, got you onto the Leonardo
supercomputer, and rebuilt your validation pipeline so its numbers can be trusted.

Nothing about your thesis topic changed. What changed is that the work is now
**findable, backed up, reproducible and running on a cluster** instead of scattered
across a laptop, a dead conda environment and a GitHub repo nobody had looked at.

```
   22 Nov          23 Nov           25 Nov            26 Nov
     |               |                |                 |
  figure out      plan to          get onto         back up code,
  where you       4 February       Leonardo         recover lost work,
  stopped                                           build the pipeline
     |               |                |                 |
  STATUS doc     CHECKLIST       smoke test        pipeline runs
                                 passes            on the cluster
```

---

## 2. Day by day, what we actually did

### 22 November — finding where you stopped

Your notes (`tesi_notes.docx`) end on **24 June**. But files in the folder are dated up
to **9 July**. So the notes were not the whole story, and I reconstructed the missing
two weeks from the code and output files themselves.

**You stopped on 9 July**, in the middle of choosing which count-filtered dataset to
use. The reason: your working dataset (`cf20_cf200`) contains only **6 strong binders**
in training. Six. You were scanning all 20 dataset files to find one with enough.

| Dataset | Peptides | Strong binders | Reads per strong binder |
|---|--:|--:|--:|
| cf1 | 6,987,694 | 1,110,463 | 5 |
| cf20_cf50 | 261,435 | 1,460 | 68 |
| cf20_cf200 (what you use) | 58,579 | **6** | 252 |

Loose filters give you many "strong binders" that are barely measured. Strict filters
give you almost none. `cf20_cf50` looks like the compromise — still needs your
supervisor's agreement.

I also found **seven problems**, the worst being a leak (section 4 below).

**Produced:** `docs/THESIS_STATUS.md`, `docs/CLEANUP_PLAN.md`

### 23 November — a plan with dates

You told me 4 February is when the thesis must be finished. We turned that into a
ten-week plan, then merged all of `tesi_notes.docx` into the status document in date
order, so there is one place that tells the whole story from January onwards.

**Produced:** `docs/THESIS_CHECKLIST.md`, work log inside `THESIS_STATUS.md`

### 25 November — Leonardo

Your guide PDF showed `ssh username@login.leonardo.cineca.it` and nothing else, which
cannot work: CINECA has no password login. The real chain is:

```
  ┌──────────────┐    step ssh login     ┌───────────────┐
  │ your laptop  │ ────────────────────► │ browser opens │
  │    (WSL)     │                        │ user+pass+OTP│
  └──────┬───────┘                        └───────┬───────┘
         │                                        │
         │        12-hour certificate             │
         │ ◄──────────────────────────────────────┘
         │
         │  ssh dzianni0@login.leonardo.cineca.it
         ▼
  ┌─────────────────────────────────────┐
  │ Leonardo login node (no GPU, 10 min)│
  │   sbatch ──► compute nodes          │
  └─────────────────────────────────────┘
```

The certificate lives in an **ssh-agent** and expires after 12 hours. That is why the
upload failed the next morning: not a broken setup, just an expired certificate.

**Your allocation:** account `IscrC_DOMBO26`, **14,400 hours**, valid to August 2027 —
seven months past your deadline. Compute is not a constraint on this thesis.

**Produced:** `docs/LEONARDO_ACCESS.md`, `hpc/smoke_test.py`, `hpc/smoke_test.slurm`

### 26 November — backup, recovery, and the pipeline

Three things happened, and the middle one matters most.

---

## 3. The git clean-up, and what it dug up

Your laptop and GitHub had drifted apart for months.

```
   YOUR LAPTOP                         GITHUB
   ───────────                         ──────
   work up to 9 July                   13 manual uploads, last 7 July
   401 untracked files                 had 3 files your laptop lacked
   29 GB, no .gitignore                including ceiling_models_eluate.ipynb
```

Two traps, both avoided:

1. **`git add .` would have staged 29 GB**, including 25.8 GB of obsolete model files.
   GitHub rejects anything over 100 MB, so it would have failed slowly. We added a
   `.gitignore` first.
2. **One commit contained only deletions** — my mistake: I gave you an `add` command
   naming a file that did not exist yet, and git aborts the whole command when one
   path is missing. Caught before pushing.

Then, recovering what was only on GitHub, we found:

**`ceiling_models_eluate.ipynb`** — a notebook with no copy on your laptop, containing
four models evaluated in a way you had not used elsewhere.

**`peptide_features_test.parquet`, 21 MB** versus your local 1.9 MB — the older feature
table that still contains the **640 ESM2 embedding columns** your notes say went
missing.

---

## 4. The science: two findings and one correction

### Finding 1 — the leak (critical, and it explains a failure)

In `wash_pred.ipynb`, the July classifiers used two columns they should not have:

- **`Y1`** is exactly `wash1 > 0.7`. It is part of the answer.
- **`pep_ID`** runs 0–0.7 M in training but up to 24 M in test.

Because of `pep_ID`, the models broke on unfamiliar ID ranges:

| pep_ID range | Recall, weak binders |
|---|--:|
| < 0.7 M (training range) | 0.91 |
| 0.7 – 3 M | 0.72 |
| 3 – 10 M | 0.41 |
| > 10 M | **0.03** |

**The July collapse was largely this bug, not proof that the task is impossible.**
Those classifiers need rerunning without the two columns.

### Finding 2 — models under-predict strong binders

The recovered notebook scores every model on the full test set *and* on the strongest
peptides:

| Model | Full test R² | Top 5% R² |
|---|--:|--:|
| CNN | 0.207 | −9.44 |
| One-hot + engineered | 0.203 | −10.41 |
| One-hot only | 0.156 | −12.28 |
| One-hot + chemical class | 0.151 | −12.24 |

All four fail in the same place. Feature importances across them converge on
**cysteine and tryptophan**, matching your 23 June motif analysis from a different
angle.

### The correction — I over-read that finding, and the test caught it

I first told you this proved the tail is unlearnable. Then I ran the new pipeline on
**fake data with a clean, known signal**, and the same collapse appeared:

```
  synthetic data, signal planted on purpose
      overall R² = 0.59      (model is genuinely good)
      top 5%  R² = −6.2      (looks catastrophic anyway)
```

So the collapse is mostly an artefact of *how you slice*. If you select peptides by
their **true** value, you pick the ones where noise happened to point upward, and any
predictor looks like it under-shoots. This is the winner's curse, not chemistry.

**The better question**, and the one your thesis actually asks:

> If I synthesise the 50 peptides the model likes best, how many are really strong?

Selecting by *prediction* instead of by truth, the same "catastrophic" model gave
**5.2× enrichment**: 52% of its top 50 were genuinely in the top decile, against 10% by
chance. That is a useful model.

The pipeline now reports both. The honest thesis claim is narrower but still real:
*point prediction degrades in the tail for every model family alike, so ranking and
enrichment are the right success criteria.*

---

## 5. The pipeline: what was wrong and what replaced it

Your old `best_model_oof.py` was optimistic in four ways. The core idea of the fix is
simple: **anything that looks at the answer must happen inside the training part of a
fold.**

```
  OLD  (leaky)
  ┌──────────────────── all training data ────────────────────┐
  │ mine motifs ──► rank features ──► pick top 200            │
  └────────────┬──────────────────────────────────────────────┘
               │ then split into folds
               ▼
     fold 1  fold 2  fold 3  fold 4  fold 5
       │                                      the motifs and features were
       └── scored here ◄─────────────────────  chosen using THIS fold too
                                               and early stopping watched it

  NEW  (clean)
     fold 1  fold 2  fold 3  fold 4  fold 5
     ┌────────────────────────────────┐  ┌──────┐
     │ training rows of this fold     │  │ held │
     │  mine motifs                   │  │ out  │
     │  rank + pick top 200           │  │      │
     │  ┌────────────┬──────────────┐ │  │      │
     │  │ fit rows   │ stop rows    │ │  │      │
     │  │            │ early stop   │ │  │      │
     │  └────────────┴──────────────┘ │  │      │
     └────────────────────────────────┘  └───┬──┘
                                             │
                              scored once ◄──┘
```

The four fixes:

1. **Motifs mined per fold**, on its training rows only.
2. **Feature ranking per fold**, on its training rows only.
3. **Early stopping on an inner split** carved out of the training rows — and that
   split is group-aware too, so a peptide's near-twin cannot sit on both sides.
4. **No silent fallback.** The old script quietly used random folds when the
   distance-aware helper was missing, which invalidates the number it prints. The new
   one stops with an error.

Plus a guard: if `Y1`, `pep_ID` or any wash column ever reaches the feature matrix, the
script refuses to run.

### How it is laid out

```
  pep_nolog_sum_cf20_cf200_train.csv   (58,579 peptides)
             │
             ▼
     pipeline.py build                 ← no labels used, so safe on all rows
             │
             ├─ VHSE8 ................  96 features
             ├─ physicochemical ......  27
             ├─ metal / spacing ...... 596
             ├─ candidate motifs ..... 2,467
             └─ Hamming clusters ..... 29,414 groups
             │
             ▼
     features_cf20_cf200/              ← cached once, reused by every run
             │
             ▼
     pipeline.py oof                   ← labels used, inside folds only
             │
             ├─ R², RMSE, correlations
             ├─ by slice of true value (artefact-prone, for comparison only)
             └─ precision@k + enrichment (the decision-relevant numbers)
```

**A good sign:** the build produced **29,414 clusters**, exactly the number your June
notebook printed. The reimplementation reproduces your original grouping, so new
results stay comparable with old ones.

---

## 6. What is running, and what is stuck

| Thing | State |
|---|---|
| Leonardo access | ✅ working, certificate renews daily |
| Smoke test (job 65257390) | ✅ passed, XGBoost 5.4 s on 8 free cores |
| Feature build (job 65309315) | ✅ done in 149 s |
| OOF validation | ⏸ **waiting on you** — `motif_score()` in `hpc/pipeline.py` |
| Git merge with GitHub | ⚠️ **not confirmed** — commit is correct, merge and push still to do |
| Logistic classifiers rerun | ⬜ not started |
| Supervisor email | ⬜ not sent |

### The one piece waiting for you

`hpc/pipeline.py` has a `TODO(human)` in `motif_score()`. It takes two count arrays —
how many high-target and low-target peptides contain each motif — and returns a score
saying how informative each one is.

Three options, each with a real trade-off:

- **support difference** — what your notebook used; simple, but favours common motifs
- **log odds ratio** — catches rare-but-discriminative motifs; needs a pseudocount so
  it does not divide by zero
- **chi-square** — gives significance, but grows with sample size

Your own `THESIS_STATUS.md` recommends the odds ratio. Until this function exists, the
OOF job stops with `NotImplementedError`.

### Costs, so you can stop worrying about them

The tree models run on `lrd_all_serial`, which is **not charged**. Your 14,400 hours are
untouched and only needed for the CNN and the GNN. Compute is not a limiting factor.

---

## 7. What happens next

```
  NOW ──────────────────────────────────────────────────► 4 FEB
   │         │              │            │           │
   │      10 Jan         18 Jan       25 Jan      4 Feb
   │    experiments      draft to    corrections  finish
   │      freeze         supervisor
   │
   └── this week: supervisor email, finish the merge,
       motif_score, rerun the classifiers
```

Dated detail is in `docs/THESIS_CHECKLIST.md`. The two dates that matter: **experiments
stop on 10 January**, and **the draft reaches Prof. Sezerman on 18 January**.

The email is the real blocker. Three of your decisions depend on his answer:

1. **Keep the graph neural network, or change the title?** Your approved title promises
   a GNN and no GNN code exists.
2. **Which count filter?** Six strong binders is not enough to work with.
3. **Is the binder classification worth keeping** now the leak is understood?

---

## 8. Your files, and what each one is for

| File | What it is |
|---|---|
| `docs/THESIS_STATUS.md` | Where everything stands, plus the full dated work log |
| `docs/THESIS_CHECKLIST.md` | Week-by-week plan to 4 February |
| `docs/LEONARDO_ACCESS.md` | How to log in, what things cost, how to run jobs |
| `docs/CLEANUP_PLAN.md` | What is safe to delete from the 29 GB folder |
| `hpc/pipeline.py` | The validation pipeline — build and oof |
| `hpc/build_features.slurm` | Job script for the feature build |
| `hpc/run_oof.slurm` | Job script for the validation run |
| `hpc/smoke_test.py` | Proves the cluster setup works; costs nothing |

### Two things to be careful with

- **Never run "Run All" on `wash_pred.ipynb`.** It overwrites feature files the current
  code cannot rebuild.
- **Never `git add .` in this folder.** 29 GB, and no `.gitignore` existed until this
  week.
