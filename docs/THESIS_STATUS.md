# Thesis status (reviewed 22-23 Nov 2026)

Deadline: **the thesis must be finished by 4 February 2027.** Day-by-day plan in `THESIS_CHECKLIST.md`.

## Where you stopped

**9 July 2026: choosing which count-filtered dataset can support strong / medium / weak binder classification.**

Your last script (`temp_motif_algo.py`, 8 July) scanned all 20 files in `dataset/` for class-specific motifs.
Its last output is `temporal_motif_by_dataset_file/motif_counts_by_file.csv` (9 July).
`tesi_notes.docx` ends on 24 June, so none of the July work was in your notes.

The reason for the scan: the working dataset (cf20_cf200) has only **6 strong binders** in train (wash4 > 0.8).

| Train file | Peptides | Eluted (wash4=0) | Strong | Mean reads per strong | Specific motifs S/M/W |
|---|--:|--:|--:|--:|--:|
| cf1 | 6,987,694 | 2,928,052 | 1,110,463 | 5 | 1/0/1 |
| cf5 | 2,363,433 | 552,930 | 308,119 | 12 | 0/0/2 |
| cf20 | 695,745 | 88,665 | 28,449 | 30 | 1/0/1 |
| **cf20_cf50** | 261,435 | 14,198 | 1,460 | 68 | 3/0/4 |
| cf20_cf100 | 119,857 | 1,913 | 94 | 133 | 4/0/5 |
| cf100 | 119,904 | 1,927 | 92 | 136 | 3/0/5 |
| cf20_cf150 | 77,687 | 537 | 21 | 193 | 3/3/6 |
| cf20_cf200 (current) | 58,579 | 270 | 6 | 252 | 4/2/7 |

Loose filters give many "strong" peptides with very few reads, strict filters give almost none.
**cf20_cf50 looks like the best compromise.** This is a suggestion to confirm with your supervisor.

---

# Work log

The content of `tesi_notes.docx` in time order, with the July work added from the files.
`tesi_notes.docx` is unchanged and remains the original.

- Dates in **bold** are given in the notes. Others are inferred from file timestamps and marked *(inferred)*.
- Entries marked *(from files)* are not in the notes; they come from code and outputs in this folder.
- Tables give **R² only**. RMSE, MAE, Pearson and Spearman for every run are in the original notes.
- Comments added during this review are marked **Review note**.

## January-February 2026: topic and proposal

**8 Jan** — application form signed. Title: *Graph-Based Deep Learning for Predicting and Interpreting
Peptide-Molybdenum Binding from Experimental Elution Data*. Internship from **15 Feb** at Acıbadem University
(Istanbul), supervisor Prof. Ugur Sezerman, collaborator Dr. Muhammet Baldan. *(from files: `Thesis_Form_DZ.pdf`)*

**First topic idea.** Language-model-based peptide design: fine-tune a protein language model (ESM, ProtGPT2)
to generate metal-binding peptides conditioned on known motifs or targets. The PepMLM approach could be adapted:
concatenate the metal-binding site sequence with a masked region and train the model to predict peptide sequences.
A model built on known binders can then score new peptides. This is purely sequence-based and can be compared
with structure-based approaches; it leans on existing models and focuses on data handling and interpretation.

**Second formulation.** Train a protein language model to predict the binding affinity of proteins to metal
cations (for example sequences with negatively charged regions). The model generates embeddings from the
physicochemical and structural properties of the sequence. Training data would be both experimental (molybdenum
affinity) and computational. Protein language models generate high-dimensional embeddings that encode complex
sequence relationships.

**Reading:**
- Dai, X., Wang, R. & Zhang, Y. Topological deep learning for enhancing peptide-protein complex prediction.
  *Commun Chem* 8, 347 (2025). https://doi.org/10.1038/s42004-025-01727-4
- Spallacci, C., Chino, M., Rosato, A. et al. A bioinformatics approach to design minimal biomimetic
  metal-binding peptides. *Commun Chem* 8, 296 (2025). https://doi.org/10.1038/s42004-025-01702-z

## 19 February 2026: the primary dataset

**Primary database retrieved 19/02/2026.** Built from a phage display experiment. Molybdenum was used as the
surface because it matters in medical applications such as prosthetics. The molybdenum binding rate was measured,
then chemicals were used to measure the binding rate several times, counting the peptides left in the solvent.
Three washes with different solvents were applied, to see which peptides stay attached to the surface.

- All peptides are **12 amino acids** long.
- The number shown for each wash is the **percentage of that peptide washed out**.
- **wash4** is the amount of peptide remaining after the three washes.
- The experiment is not only about molybdenum binding capacity, but about binding capacity under different
  solvents, which gives more information about binding features.
- Peptides with similar physicochemical features bind in similar ways, so a model that accounts for those
  features can predict binding rate without wet-lab work.
- Count filters were applied after the experiment to make training easier: the experiment covered ~1 million peptides.
- **VHSE8 encoding** is specific to peptides, compact, and performs well.
- Plan: build the primary dataset from wet-lab data plus online sequences, then add features to improve accuracy.

**Ideas noted for later:**
- Integrate alpha and beta propensity and backbone flexibility (look for parameters in AlphaFold). Flexible
  peptides may bind better, and a peptide that takes an alpha or beta configuration may bind better.
- Consider correlation between amino acids, to capture longer-distance motifs with language models.
- For the wash limit: take a pool of peptides and predict which ones are washed off by the first solvent.

**Review note.** The third idea became the binder-vs-eluted classifiers of July. The first two were never
implemented and are good "future work" material.

## 23 March 2026: sequential (hazard) regression

**MY TASK 23/03/2026.** The notebook builds and evaluates a sequential regression pipeline for peptide elution
across the molybdenum wash experiment. It prepares peptide-level targets for the four wash fractions, then uses a
hazard-style structure: one model predicts wash1 directly, a second predicts wash2 conditional on surviving wash1,
a third predicts wash3 conditional on surviving the first two. wash4 is reconstructed from these, so the full wash
profile stays physically consistent. A separate COAM regressor is trained as a single-summary baseline.

R² on test:

| Model | Wash1 | Wash2 | Wash3 | Wash4 (recon) | COAM |
|---|--:|--:|--:|--:|--:|
| XGBoost | 0.987 | 0.977 | **-0.480** | 0.971 | 0.988 |
| Random Forest | 0.411 | 0.087 | **-0.612** | 0.219 | 0.455 |

**Your interpretation.** Performance is very strong for wash1, wash2, reconstructed wash4 and COAM, so the model
captures the dominant sequence patterns behind early elution and overall retained fraction. COAM performs almost
as well as the best wash-specific models, which suggests overall binding tendency is highly learnable.

The contrast between COAM and the individual washes is the important part. COAM is easier because it is a smoothed
summary of the whole process, so noise from individual steps averages out. Wash-specific models learn finer
distinctions about *when* a peptide comes off. Wash1 and wash2 still hold strong, stable signal; later stages are
much harder.

Wash3 is the main unresolved issue. Its RMSE and MAE are small, but R² is negative and correlations are very weak,
so the model is not learning a reliable relationship. Likely wash3 has very low variance, tiny values and high
experimental noise, so predicting the mean beats the learned model on squared error. Late-stage elution appears
either much less sequence-driven, less well measured, or both.

Summary: early washes are highly predictable; COAM is a strong, stable summary target; wash3 is the bottleneck and
probably reflects a data, biology or noise limitation rather than a modelling failure.

**Limitation spotted in the same session.** The regression block does not use previous wash amounts as explicit
features. It predicts conditional wash fractions from peptide-only descriptors, then reconstructs downstream mass
by residual calculation. The feature matrix is position-wise VHSE8 plus peptide-level physicochemical flags; the
wash columns are dropped before training. For example:

- peptide 1: wash1=0.4, wash2=0.4 → R1=0.6, R2=0.2, h2=0.4/0.6=0.667
- peptide 2: wash1=0.6, wash2=0.2 → R1=0.4, R2=0.2, h2=0.2/0.4=0.5

So the problem is not only R2. The real limitation is that the wash2 model is trained on h2_true but still only
sees peptide features, not the realized or predicted wash1/R1. The same holds for wash3, which uses R2 only in
reconstruction, not as an input state.

**Review note.** These R² values near 0.98 were never reproduced after the pipeline changed. Later runs give
0.14-0.32 for wash1. **Do not cite the 23 March numbers in the thesis.**

## 1 April 2026: autoregressive state, then binder weighting

**TASKS FOR 1/04.** Pass information about what remains into the next wash. If peptide 1 has wash1 0.4 and wash2
0.4, R2 is 0.2; peptide 2 with wash1 0.6 and wash2 0.2 also gives R2 0.2. The R2 value is the same, but the two
cannot be treated the same way: the washes use different solvents and the peptides differ. Use wash1 as a feature
of the wash2 model.

How to do it, with a sequential/autoregressive model:

- model_w1: peptide features → w1 or h1
- model_w2: peptide features + w1_pred + R1_pred + wash-2 solvent/stage features (e.g. pH) → h2
- model_w3: peptide features + w1_pred + w2_pred + R2_pred + wash-3 solvent/stage features → h3

Reconstruction: `R1_pred = 1 - w1_pred`, `w2_pred = h2_pred * R1_pred`, `R2_pred = R1_pred - w2_pred`,
`w3_pred = h3_pred * R2_pred`.

Two points recorded:
- **Causality is forward.** wash2 relies on wash1, wash3 on wash1 + wash2; wash1 must not rely on later washes
  unless you build a joint model.
- Because each wash uses a different solvent, add explicit stage/solvent descriptors to each downstream model.
  Without them the model knows peptide identity but not the chemistry of the current step.

Sequential vs joint:
- *Sequential:* predicts in real process order, each step using only past and current information. Valid for
  deployment, because later washes are unknown when predicting wash1.
- *Joint:* predicts all washes together as one correlated output vector, and can learn that they co-vary. If
  wash1 uses later washes as inputs, that is valid only if those are inferred internally at the same time, not
  given as known features.

| Run | Wash1 | Wash2 | Wash3 | Wash4 | COAM |
|---|--:|--:|--:|--:|--:|
| XGB sequential | 0.136 | -0.079 | -0.625 | -0.021 | 0.315 |

**Then: weight stronger binders.** The reliable direction is not to discard weak binders, but to change what they
contribute. Use both ideas together: give stronger binders more weight in the loss, and still use weak binders to
teach the transition between washes.

1. wash1 model: train on all peptides, with sample weights rising with binding strength (higher weight when wash4
   is high, or when retained mass after early washes is high).
2. wash2 model: train on all peptides with enough remaining mass after wash1, using wash1_pred and R1_pred as
   features. Weak binders are useful here because their high wash1 tells the model little mass remains for wash2.
3. wash3 model: same idea, using wash1_pred, wash2_pred, R2_pred.

Weak binders should not be ignored: high wash1 means the peptide is mostly removed early, so later washes should
be small, which helps downstream models learn realistic residual behaviour. What to weight more: peptides with
high final retention, high R1 and R2, and low experimental noise if it can be estimated from total.

Implemented via `binder_stage_weights()`, which upweights stronger binders using wash4 as a strong-binder signal,
R1_true / R2_true as retained-mass signals, and sqrt(total) as a confidence term from counts:

```
wash1 weight = sqrt(total) * (0.25 + wash4 + R1_true)
wash2 weight = sqrt(total) * (0.25 + wash4 + R1_true)
wash3 weight = sqrt(total) * (0.25 + wash4 + R2_true)
coam  weight = sqrt(total) * (0.25 + wash4)
```

So strong binders matter more, high-count observations matter more, and weak binders still contribute through the
0.25 floor. sqrt(total) prevents very high-count peptides from dominating.

| Run | Wash1 | Wash2 | Wash3 | Wash4 | COAM |
|---|--:|--:|--:|--:|--:|
| XGB sequential + binder weights | 0.319 | 0.055 | -0.499 | 0.159 | 0.492 |

**Then: single-point mutations.** Peptides differ by single point mutations, so each position should be treated as
separate information, which captures mechanistic behaviour.

Already position-specific: all peptides are length 12 in both CSVs; the notebook uses flattened VHSE8 per position
(`vhse_pos1_d1` … `vhse_pos12_d8`) and position flags (`coord_pos_1` … `coord_pos_12`). A mutation at position 5
changes the position-5 features, not the whole peptide uniformly.

Still missing: the model does not know the mutation relative to a parent or reference peptide. It sees the absolute
sequence at each position, but not which position was mutated, from which amino acid to which, or whether two
peptides belong to the same single-mutation family. So it captures positional chemistry but not full
mutation-effect mechanics. Next step would be mutation-aware features: reference peptide / family ID, mutated
position, wild-type AA, mutant AA, delta-VHSE at the mutated position.

**Review note.** Mutation-aware features were never implemented. Worth one paragraph in Future work.

## 8 April 2026: removing redundant state features

**TASK 8/04: delete one between R1_pred and w1_pred** — having both as inputs is not useful.

Using both w and R features in later models is mainly a way to encode system state after earlier washes.
For model 2, w1_pred says how much is expected to have come off in wash 1, and R1_pred = 1 - w1_pred says how much
remains available for wash 2. Since h2 is a conditional fraction (wash2 / R1), R1_pred is the more physically
meaningful quantity: a predicted h2 of 0.3 means a very different absolute w2 depending on whether R1_pred is 0.8
or 0.1. w1_pred is partly redundant, though trees can still split on the "already released" reading.

For model 3, w1_pred and w2_pred describe what has been released in the first two washes, and
R2_pred = 1 - w1_pred - w2_pred describes what remains for wash 3. Again R2_pred is the key state variable, while
the history can matter if stage-3 behaviour depends not just on how much remains but on how that pool was reached.

- R1_pred / R2_pred: remaining mass available for the next wash
- w1_pred / w2_pred: release history from prior stages

One caveat: R1_pred is fully determined by w1_pred, and R2_pred by w1_pred and w2_pred, so they are mathematically
redundant — the notebook was giving the model two equivalent views of the same state, not two independent signals.
**Not wrong, but redundant: only the R features were kept.**

| Run | Wash1 | Wash2 | Wash3 | Wash4 (recon) | COAM |
|---|--:|--:|--:|--:|--:|
| XGB sequential | 0.317 | 0.061 | -0.497 | 0.175 | 0.482 |
| Random Forest sequential | 0.401 | 0.098 | -0.610 | 0.211 | 0.458 |

**Also on the list for 8/04:**
- Implement solvent/stage features. Check whether concatenating physicochemical information with solvent gives the
  model more to work with: one experimental feature shared by all peptides in all washes is not informative.
- Check that the model is trained on the train set and evaluated on the test set, and demonstrate how to use the
  model on new sequences.
- Work out what the values in `features_df_train` mean.
- Read the paper on the GEMMI algorithm.
- On forward causality: during training, do not use true wash1 as a feature for wash2 unless you do it with
  out-of-fold predictions, otherwise you leak target information. Train-time state features should come from
  out-of-fold predictions; test-time state features are generated forward from the fitted earlier-stage models.

**Review note.** Solvent/stage features were never added (no per-stage column exists in the feature table). The
out-of-fold state features *were* implemented. The question about the meaning of `features_df_train` is answered in
the feature documentation below.

## April 2026 *(inferred)*: feature table documentation

The notebook builds peptide-level features, trains XGBoost and RandomForest, saves cached feature tables and
models, and provides an inference cell for new peptide sequences. Starting from
`df_train = pd.read_csv("pep_nolog_sum_cf20_cf200_train.csv")`, three groups are computed.

**1. Raw metadata and targets**, kept from the original data:
`pep_ID`, `peptide`, `total`, `wash1`, `wash2`, `wash3`, `wash4`, `Y1`, `coam`.

**2. VHSE8 positional features.** Each amino acid is encoded with an 8-dimensional VHSE descriptor, so a 12-aa
peptide gives 12 × 8 = 96 features, named `vhse_pos1_d1` … `vhse_pos12_d8`.

**3. Physicochemical features** at peptide level: `len`, `net_charge_sidechain`, `mean_hydro_kd`, `std_hydro_kd`,
`aromatic_count`, `basic_count`, `acidic_count`, `coord_count`, `polar_frac`, `hydrophobic_frac`, `has_H`, `has_C`,
`has_D`, `has_E`, `has_Y`, `coord_pos_1` … `coord_pos_12`.

These are concatenated into `features_df_train`. ESM2 embeddings may be appended if that cell is run.

**Sequential wash modelling.** Residual state: `R1_true = 1 - wash1`, `R2_true = 1 - wash1 - wash2`. Conditional
fractions: `h1_true = wash1`, `h2_true = wash2 / R1_true`, `h3_true = wash3 / R2_true`. So stage 1 models wash1,
stage 2 wash2 conditional on what survived wash1, stage 3 wash3 conditional on what survived wash1 and wash2. This
respects the sequential nature of the process.

**Review note.** `Y1` is in the kept columns. It equals `wash1 > 0.7` exactly, so it is a label, not a feature.
The regression code drops it; the July classifiers did not. See problem 1.

## 6 May 2026: harder test split, then feature ablations

**TASK FOR 6/05.**
- Remove peptides 1, 2, 3 and 4 mutations away from the training dataset.
- Group trimers to give more generalizable features (use the alphabet).

*(First progress report, `zianni_report1.docx`, also dated 6 May.)*

Performance after cleaning the test set, keeping only peptides 5-8 mutations away:

| Run | Wash1 | Wash2 | Wash3 | Wash4 (recon) | COAM |
|---|--:|--:|--:|--:|--:|
| XGB sequential | 0.222 | -0.012 | -0.381 | 0.112 | 0.317 |

Performance is low because the split is difficult and the current feature set is too generic. VHSE8 may be partly
redundant, but the bigger missing piece is compact, task-specific metal-binding, residue-spacing and motif
features. Useful additions: coordinating residues (H, C, D, E, Y, maybe S and T), acidic/basic balance, spacing
between coordinating residues, terminal enrichment, local hydrophobic/charged segments, residue-pair patterns.

**Feature ablations** (XGBoost unless stated; 1 constant and 23 highly correlated columns removed):

| Feature set | Features | Wash1 | Wash2 | Wash3 | Wash4 | COAM |
|---|--:|--:|--:|--:|--:|--:|
| vhse_physchem_metal / all_no_esm | 695 | 0.230 | -0.009 | -0.384 | 0.113 | 0.310 |
| physchem_metal | 599 | 0.227 | -0.007 | -0.384 | 0.114 | 0.309 |
| all | 1335 | 0.225 | -0.008 | -0.383 | 0.110 | 0.314 |
| physchem_only | 8 | 0.080 | -0.038 | -0.390 | 0.016 | 0.112 |
| vhse_only | 96 | 0.159 | -0.008 | -0.392 | 0.058 | 0.252 |
| esm2_only | 640 | 0.173 | -0.016 | -0.381 | 0.064 | 0.281 |
| Random Forest | — | 0.199 | -0.031 | -0.476 | 0.123 | 0.249 |

**Conclusion recorded in the first report.** Redundancy alone is not the main problem. The limitation is not simply
too few features or the wrong regressor, but a combination of difficult train/test extrapolation, generic sequence
descriptors that do not capture metal-binding mechanisms, and weak or noisy signal in later washes, especially
wash3.

## May 2026 *(inferred)*: temporal motif features

**Temporary motif feature implementation.** To complement position-specific VHSE8 and global physicochemical
descriptors, a position-independent temporal motif strategy inspired by MHC-PPM. Peptides are treated as ordered
sequences of amino-acid or biochemical-property events. Motifs are ordered event pairs within a flexible distance
window, for example a coordinating residue followed by an acidic residue within 2-6 positions. Motifs enriched in
high-retention or high-COAM peptides are mined **from the training set only** and converted into binary features,
then concatenated with the existing descriptors.

Workflow: define amino-acid property groups → convert each peptide into raw-AA and property events → find pair
motifs A → B within 1-8 positions → mine motifs separately from high- and low-scoring training peptides → keep
motifs that best separate high from low → turn them into 0/1 features.

How 200 features per family (e.g. `retention_motif`) are created. Each is a binary indicator of a rule such as
`retention_motif_26_AA_W_to_PROP_AROMATIC_d1_8`: 1 if the peptide has a tryptophan followed 1-8 positions later by
an aromatic residue, else 0. The rules are chosen by:

1. Splitting training peptides into high- and low-wash4 groups (top and bottom 25%).
2. Enumerating pairs of amino-acid or property events across distance windows 1, 2-3, 4-6 and 7-8.
3. Keeping pairs with enough support: `support >= 0.05` and `count >= 10` in that group. A peptide counts once per
   rule even if the pattern occurs several times.
4. Ranking rules by `abs_support_diff = |support_high - support_low|`. A motif does not need to pass in both
   groups: it can pass in high-wash4 peptides and be absent from low-wash4 ones.
5. Keeping up to 300 distinct rules; in this run 200 remained after duplicate removal.

So these are not 200 numeric descriptors from physicochemical averages, but 200 learned sequence-pattern flags,
selected using the wash4 target.

Results by feature mode, with distance-aware out-of-fold validation (Hamming radius 2) and the 5-8 mutation test
set. Validation R² for wash4 / test R² for wash4 and COAM:

| Feature mode | Features | OOF Wash4 | Test Wash1 | Test Wash4 | Test COAM |
|---|--:|--:|--:|--:|--:|
| motif_only | 217 | 0.241 | 0.213 | 0.185 | 0.283 |
| physchem_motif | 225 | 0.256 | 0.237 | 0.197 | 0.294 |
| metal_motif | 808 | 0.244 | 0.240 | 0.184 | 0.315 |
| physchem_metal_motif | 816 | 0.257 | 0.231 | 0.186 | 0.326 |
| vhse_physchem_metal_motif | 912 | 0.262 | 0.240 | 0.189 | 0.325 |
| esm_motif | 857 | 0.009 | 0.214 | 0.110 | 0.301 |
| all (RF) | 1552 | — | 0.240 | 0.155 | 0.288 |
| vhse_only (RF) | 96 | — | 0.187 | 0.090 | 0.214 |
| vhse_physchem_metal_motif (RF) | 912 | — | 0.243 | 0.153 | 0.293 |

Wash2 and wash3 stayed near zero and negative throughout (full numbers in the notes).

**Review note.** The June cache contains no ESM columns, so `esm_motif` is motifs only. See problem 5.

## 12 June 2026: CNN regressors *(from files)*

Not in the notes. Two convolutional models on the same train/test split, multi-scale dilated convolutions with
attention pooling, in `M10_multiscale_dilated_cnn_regularized/` and `M11_aa_chem_cnn_attention_vhse8route2_global/`.

| Model | Test Wash4 R² |
|---|--:|
| M10 multiscale dilated CNN, regularized | 0.193 |
| M10 with VHSE8 + metal features | 0.197 |
| M11 aa-chem CNN, attention, VHSE8 route 2 + global | 0.211 |

M11 also has top-200 and top-50 global-feature retrains with permutation importance.

**Review note.** All of these select the best epoch on the test set. See problem 2.

## June 2026: the strong-binder ceiling *(recovered from GitHub, 26 Nov)*

`ceiling_models_eluate.ipynb` existed only on GitHub, never on the laptop. It is the most thesis-ready negative
result in the whole project. Four models, each scored on the full Hamming 5-8 test set and then on the top
slices of true wash4:

| Model | Features | Train R² | Test R² | Top 25% | Top 10% | Top 5% |
|---|--:|--:|--:|--:|--:|--:|
| M10 CNN, aa + chemical-class embeddings | — | 0.333 | 0.207 | -2.52 | -6.12 | -9.44 |
| M04 one-hot + 33 engineered features | 273 | 0.619 | 0.203 | -2.71 | -6.66 | -10.41 |
| One-hot only | 240 | 0.732 | 0.156 | -3.12 | -7.66 | -12.28 |
| One-hot + chemical class | 300 | 0.787 | 0.151 | -3.12 | -7.67 | -12.24 |

Mean under-prediction on the top 5%: 0.18 to 0.21. True mean retention there is 0.585, predicted 0.37 to 0.41.

**Important correction, 26 November.** Do not report these tail R² values as a scientific finding on their own.
Slicing by *true* value guarantees a collapse even for a good model, for two reasons: the slice has almost no
variance left for R² to explain, and label noise means the selected points are biased upward, so any predictor
appears to under-predict them. This is the winner's-curse effect, not a property of molybdenum binding.

Measured, not argued: a synthetic dataset with a known clean signal, run through `hpc/pipeline.py`, scores
overall R² 0.59 and **-6.2 on its own top 5%**, with 0.11 under-prediction. Same shape as the table above, with
no ceiling anywhere in the data-generating process.

What the table does support is a **comparison between the four models**, which is fair because all four were
scored the same way. What it cannot support is "the tail is unlearnable".

**Ask the question the thesis actually asks instead.** Not "how accurate is the prediction for peptides that
turned out strong?" but "if I synthesise the k peptides the model ranks highest, how many are strong?" That
selects on the prediction, not on the noisy label, and it is the decision a peptide designer makes. On the same
synthetic run, the model scoring -6.2 by tail R² delivers **5.2x enrichment at k=50**: 52% of its top picks are
truly in the top decile, against 10% by chance. `pipeline.py` now reports precision@k and enrichment alongside
the tail table for exactly this reason.

So the honest framing for the Results chapter is narrower and still worth writing: *point prediction of wash4
degrades in the tail and all four model families degrade alike, so ranking and enrichment, not R², are the
right success criteria for peptide selection.* The July CNN classifier (AUC 0.80 for top-decile membership)
already supports that framing, and the 24 June count-quartile table (R² 0.19 at the lowest read counts, 0.42 at
the highest) remains valid evidence of label-quality limits, because it slices on read count rather than on the
target.

Other remedies worth one experiment each: train on logit or rank-transformed wash4, or weight the loss by true
retention.

The engineered-feature list in this notebook is also worth reusing: 33 compact descriptors built around
aromatic and cysteine chemistry (pi_density, local_polarizability_patch, CC_contact_score, terminal_WC_score,
alpha/beta propensity, flexibility), which are exactly the "compact metal-binding features" the 6 May notes
called for. Top importances across all one-hot models: cysteine and tryptophan positions, aromatic class.
That corroborates the 23 June motif correlations from an independent representation.

## June 2026 *(inferred, 3-24 June)*: top-N feature selection

**Task recorded:** redo the top-50 feature importance for wash4 only, then rerun RF and XGBoost with those top
features. The objective is to have important features that explain peptide retention, and to build higher and
higher levels of features on top of this model.

**Out-of-fold prediction.** For each training peptide the prediction comes from a model that did not train on it.
The training set is split into 5 folds: train on folds 2-5 and predict fold 1, train on 1,3,4,5 and predict fold 2,
and so on. Every training peptide ends with a prediction from a model that never saw it. Using true wash1, or a
prediction from a model trained on the same peptide, would give model 2 unrealistically good information and cause
leakage with over-optimistic performance. So OOF is used to create realistic training-time sequential features.

**Sample weights.** `binder_stage_weights()` tells the regressor that some peptides should contribute more to the
loss: `sample weight = sqrt(total counts) × binding/retention signal`. Peptides with higher total counts, higher
wash4, and a higher remaining fraction after earlier washes get more importance. The square root gives more weight
to high-count peptides, but not too aggressively.

**Total feature set composition** — 1319 base columns:
- 96 VHSE columns, `vhse_pos1_d1` through `vhse_pos12_d8`
- 9 physchem columns: len, net_charge_sidechain, mean_hydro_kd, std_hydro_kd, aromatic_count, basic_count,
  acidic_count, polar_frac, hydrophobic_frac
- 614 metal / sequence motif-engineered columns, including coord_count, has_H, has_C, has_D, has_E, has_Y,
  coord_pos_*, aa_pos*_AA, count_*, frac_*, pair-distance, terminal/region/run columns
- 600 learned motif indicators, under prefixes `retention_motif_*`, `coam_motif_*`, `wash4_motif_*`,
  `early_elution_motif_*`
- 0 ESM columns in the current `notebook_cache` version

Sequential RF adds one feature for later stages: wash1 and COAM use the 1319 base columns, wash2 adds
`seq_R1_pred`, wash3 adds `seq_R2_pred`. **Wash4 is now fit directly by an RF model, not reconstructed.**
`seq_R1_pred` and `seq_R2_pred` are not ordinary peptide descriptors but intermediate model predictions passed
forward to enforce the sequential structure: features computationally, autoregressive state variables conceptually.
They come from OOF wash1/wash2 predictions.

**Most likely causes of still-low performance with top-100 RF:**
1. The Hamming 5-to-8 test set is out-of-distribution relative to training.
2. RandomForest averages leaves and compresses predictions, especially on out-of-distribution sequences.
3. Impurity-based RF importance favours continuous VHSE features, so the wash4 top-100 selection drops many sparse
   motif features.

| RF direct, selected features | Wash4 | COAM |
|---|--:|--:|
| top-100 | 0.115 | 0.292 |
| top-50 COAM / top-200 wash4 | 0.145 | 0.293 |
| top-25 COAM / top-500 wash4 | 0.152 | 0.279 |

For COAM, performance is about the same as the full RF feature set, so the top 100 features preserve most of the
global binding signal. For wash4 it is slightly lower: the information is more distributed, so removing many
lower-ranked features hurts.

## 23 June 2026 *(inferred)*: motif correlation analysis

The motif-correlation analysis suggests peptides retained after washing are enriched for aromatic,
tryptophan-containing, cysteine-containing and coordination-related motifs. Motifs associated with lower retention
are enriched for acidic residues and small aliphatic residues such as valine, alanine and glycine. This supports
the hypothesis that molybdenum retention is influenced by a combination of aromatic/hydrophobic surface
interactions and coordination-capable residues, while acidic-rich patterns may favour elution or weaker retention.
Figure: `notebook_cache/xgb_wash4_top50_motif_pearson_spearman_bars.png`.

| Motif property | Direction with wash4 | Interpretation |
|---|---|---|
| AA_W, PROP_AROMATIC | Positive | Aromatic/bulky residues associated with retention |
| AA_C, PROP_COORD, PROP_COORD_EXT | Positive | Coordination-capable motifs associated with retention |
| PROP_BASIC, AA_H | Positive | Basic/histidine contexts may support retention |
| PROP_HYDROPHOBIC with aromatic residues | Positive | Hydrophobic-aromatic context may support surface interaction |
| PROP_ACIDIC, AA_D, AA_E | Negative | Acidic motifs associated with lower retention |
| AA_V, AA_A, AA_G | Negative | Small/aliphatic patterns associated with weaker retention |

**Do not overstate this as a mechanism yet.** The individual correlations are modest: positive motifs up to about
0.25, negative motifs down to about -0.15. Each motif alone explains only a small part of wash4 variation. The
model likely uses combinations of many weak motif signals, not one dominant motif.

**Things to find/solve** (still open):
- How were the training and test datasets defined after the phage display experiment? Random split?
- Perhaps wash4 is harder to predict because it derives from three different values.

**Review note.** This is the most thesis-ready piece of interpretation you have. Redo the statistics (odds ratio
with FDR correction) and it becomes a results section. The first open question is still worth asking Dr. Baldan.

## 24 June 2026: model selection frozen, with a warning

Hamming radius was corrected to 4 to allow GroupKFold in the final RF + XGBoost regression cell, and the results
were reviewed with an AI assistant (Codex). Every saved wash4 bundle records `cv_type=distance_aware`, 5 folds,
Hamming radius 4.

- **Best wash4 OOF model: XGBoost, vhse_physchem_metal_motif, top-500 — R² 0.274, RMSE 0.0836.**
- Top-200 is effectively tied (R² 0.273), so prefer top-200 as the simpler candidate.
- RF is consistently worse (best R² 0.217).

The count pattern is strong for the best XGB model:

| Training-count quartile | Median total | Wash4 OOF R² |
|---|--:|--:|
| Lowest | 231 | 0.190 |
| 2 | 336 | 0.251 |
| 3 | 595 | 0.319 |
| Highest | 1,899 | 0.423 |

**Immediate conclusion: wash4 predictability is materially limited by low-count, noisier labels, while the model
has useful signal for well-sampled peptides.**

Next steps recorded:
1. Freeze the modelling choice: XGB + vhse_physchem_metal_motif + top-200. Stop trying RF or nearby top-N values;
   the differences are too small to justify more tuning.
2. Add the count-stratified table to the results. Treat `total` as a label-confidence / assay-precision variable,
   not an input feature, unless it is genuinely available before prediction.
3. Run one final external evaluation only after freezing this choice. The Hamming 5-8 test has already influenced
   model selection, so label its results exploratory. For a thesis-grade final number, create a fresh, untouched
   Hamming-separated test split if the dataset allows.

The evidence supports "hard extrapolation plus heteroscedastic label quality", not a Random Forest failure. The
complete table is in `notebook_cache/summary_topn_oof_rf_xgb_wash4_coam.csv` *(file now dated 1 July)*.

**On whether more tuning could improve wash4.** There is more to test, but remaining model-only gains are likely
modest, and searching arbitrary feature sets or RF variants risks overfitting the validation scheme. The
highest-value action is to make validation fully leakage-safe first:

1. In each Hamming-group CV fold, derive motif features and select the top 200 using only that fold's training
   peptides.
2. Fit XGBoost on those fold-specific features and predict the held-out fold.
3. Compare this nested OOF R² with 0.273.

The current top-N cell ranks features using full-training models, so the held-out fold helps choose its own
features. That is mild-to-moderate selection leakage, so **0.273 should be treated as an optimistic
model-selection estimate until nested OOF confirms it.**

After that, a small predeclared XGBoost search under the same Hamming-radius-4 folds: depth 2-5;
min_child_weight 1, 5, 15; subsample / colsample_bytree 0.6, 0.8, 1.0; a few reg_lambda and reg_alpha values; and
count weighting compared across none, sqrt(total) and capped total. Keep top-200 fixed. If nested R² does not
improve by more than about 0.02-0.03, consider the feature and model family exhausted.

**The more promising route is label-aware modelling:** if wash4 derives from observed counts, evaluate a binomial
or beta-binomial target model, or empirical-Bayes shrinkage for low-count peptides. The count-stratified results
suggest this could help more than changing tree depth.

**This is where `tesi_notes.docx` ends.**

## 6-7 July 2026: binder-vs-eluted classifiers *(from files)*

Not in the notes. This is the "pool of peptides, predict which are washed off" idea from February, as
classification. Classes: eluted = wash4 == 0; weak = 0.2 < wash4 < 0.5; medium = 0.5 < wash4 < 0.8;
strong = wash4 > 0.8.

**Logistic regression**, one classifier per binder type, in `logistic_binder_vs_eluted_classifiers/` (abundance
weighted) and `logistic_binder_vs_eluted_classifiers_rowcount/` (each row equal). Train metrics are perfect or
near perfect, test metrics collapse: strong-vs-eluted predicts no positives at all, weak-vs-eluted falls to MCC
0.01. The strong classifier has only 6 positive training rows.

Also on 7 July, a **temporal-motif rewrite** (`temp_motif_algo.py`): instead of top/bottom 25% of wash4, motifs are
now mined per binder class, kept when support is at least 5% in the target class and below 5% in both others.

**CNN binary classifier** (`dilated_CNN_temp_motif.ipynb`, `M10_dilated_cnn_train_test_classifier/`): top 10% of
wash4 (class 1) against the middle 40-60% (class 0), 977 features, 17,578 training and 1,594 test peptides. Best
epoch 33: test accuracy 0.742, F1 0.752, MCC 0.484, ROC-AUC 0.802, PR-AUC 0.808.

**Review note.** The logistic models are invalid, for the reason in problem 1 — not because the task is
impossible. The CNN classifier is the more interesting result of the two: an AUC of 0.80 separating strong from
average binders. It needs a clean validation split before you can report it.

## 8-9 July 2026: scan across count filters *(from files)*

`temp_motif_algo.py` was turned into a standalone script and run over all 20 files in `dataset/`, producing the
table at the top of this document. **Work stopped here.**

---

## Results so far

| Task | Model | Validation | Test (5-8 mutations) | Can you report it? |
|---|---|--:|--:|---|
| wash4 regression | XGB, VHSE+physchem+metal+motif | R² 0.273 (top-200, OOF) | R² 0.189 (full set, earlier run) | provisional (3, 4) |
| COAM regression | XGB, same features, top-50 | R² 0.370 (OOF) | about 0.33 (full set, earlier run) | provisional (3, 4) |
| wash4 regression | CNN M10 | none | R² 0.193 | no (2) |
| wash4 regression | CNN M11 | none | R² 0.211 | no (2) |
| top 10% vs middle 20% | CNN classifier | none | AUC 0.802 | no (2) |
| binder vs eluted | logistic, both versions | none | unstable | **no (1)** |
| wash2 / wash3 | all | negative R² | about 0 / negative | yes, as a negative result |

The R² of about 0.98 from 23 March was never reproduced. Do not cite it.

**One more result sits outside this table.** Across four unrelated models, R² on the top 5% of true wash4
ranges from -9.4 to -12.3, with strong binders under-predicted by about 0.2 (June ceiling section). Treat it as
a comparison between models, not as proof that the tail is unlearnable: the same collapse appears on synthetic
data with a clean signal, because slicing on the true value is self-selecting. The defensible version of the
claim is that **ranking and enrichment, not R², are the right success criteria** for choosing peptides.

## Problems found

### 1. The logistic classifiers are invalid (critical)
`wash_pred.ipynb`, cell 12 (0-based): `leakage_or_non_feature_cols` omits `Y1` and `pep_ID`, so both were features
(they are the first two entries of `feature_columns_used.json`). Both output folders are affected.

- `Y1` is exactly `wash1 > 0.7`, so it is part of the answer. It is the top-ranked feature for medium-vs-eluted.
- `pep_ID` spans 0-0.7M in train and up to 24M in test, so the models break on high IDs. Recall on true test binders:

| pep_ID | Weak | Medium |
|---|--:|--:|
| < 0.7M (train range) | 0.91 | 0.82 |
| 0.7-3M | 0.72 | 0.82 |
| 3-10M | 0.41 | 0.45 |
| > 10M | 0.03 | 0.03 |

**The test collapse you saw in July is largely this bug, not evidence that the task is impossible.**
Fix: exclude both columns and rerun. The regression and CNN code already exclude them.

### 2. CNNs choose their best epoch on the test set
This affects M10, M11 (main run) and the July classifier. Use a Hamming-grouped validation split.
The M11 top-feature retrain already uses a validation split, but a random one, and its features follow from the main run.

### 3. Cross-validation is optimistic
- Motifs and top-N features are chosen on the whole training set (you flagged this yourself on 24 June).
- `best_model_oof.py` also early-stops on the fold it scores (not in your notes).
- The same script silently falls back to random KFold, or to radius 2, when run outside the notebook.

### 4. The test set is no longer untouched
It guided many decisions. Call those results exploratory and hold out a new set for the final number.

### 5. Feature-mode names are misleading
- The June cache has no ESM columns: XGB `esm_motif` is motifs only (300 features).
- XGB `all` has byte-identical predictions to `vhse_physchem_metal_motif`.
- top-500 and top-700 are the same 422 features (326 without VHSE), so their differences are only seed noise.

### 6. The motif criterion is fragile
- With 6 strong peptides, one peptide is 16.7% support. All 4 "strong-specific" motifs come from one peptide each.
- "Over 5% here, under 5% elsewhere" discards any motif that is common everywhere but enriched in one class.
  Use an odds ratio with FDR correction and a minimum count.
- In a 12-mer the d11_12 window can only mean position 1 to position 12.

### 7. The thesis title does not match the work
The approved-form title, proposal and README promise a **graph neural network**. No GNN code exists in this folder.
Either build a small one or agree on a new title and scope with the supervisor.

## Before you run anything

- **Do not "Run All" `wash_pred.ipynb`.** Cell 18 overwrites the root `peptide_features_*.parquet`. Those files hold
  854 motif columns that the current cell 11 cannot recreate (it now finds 13 motifs).
- `feats_impl.ipynb` is Python source with the wrong extension, and it overwrites the same parquet files.
- The folder moved from `OneDrive - ...` to `unibo/OneDrive - ...`. The `os.chdir` in the M10 and M11 notebooks is broken.
- You worked in WSL Ubuntu with conda env `thesis_env`. Ubuntu is still installed; the env was not checked.
  There is no requirements file, so export the env first.
- Git: the last commit is 18 March and was not pushed (as of the last recorded fetch). Only 12 files are tracked.
  There is no `.gitignore`, so **never `git add .`** here (29 GB).
- The signed `Thesis_Form_DZ.pdf` and two data CSVs are tracked by git. Check that the GitHub repo is private.

## Next steps

Dated plan in `THESIS_CHECKLIST.md`. In short:

1. Supervisor decisions: GNN or new title, count filter, report dates.
2. Repair: rerun the classifiers without `Y1` and `pep_ID`; rebuild the split with a fresh untouched test set;
   one grouped CV that mines motifs, selects features and early-stops inside the training folds.
3. Final experiments: XGBoost, CNN, GNN if kept; count-aware target; motif enrichment with proper statistics.
4. Write in parallel: Data and Methods chapters can start now.

Still unanswered from your notes: how the original train/test split was made.

## What this review did not cover

No model was loaded and no code of yours was run. Metrics come from saved outputs and your notes.
Not read: the reference PDFs, images embedded in documents, the contents of the Hamming xlsx, the large CSVs,
every cell of the older notebooks, and the state of GitHub.
