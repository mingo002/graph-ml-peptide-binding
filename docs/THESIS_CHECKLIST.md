# Thesis checklist: finished by 4 February 2027

**The thesis must be complete on 4 February 2027.** That is 10 weeks from 23 November 2026.
Status, results and the full work log: `THESIS_STATUS.md`. Cluster access: `LEONARDO_ACCESS.md`.

Two dates drive everything else:

- **Experiments freeze: 10 January.** Anything not finished by then becomes "future work". Three weeks of
  writing and correction after that is the minimum that works.
- **Full draft to Prof. Sezerman: 18 January.** He needs two weeks to read and for you to act on his comments.

The application form also requires a third report "a month before delivering the thesis to the Bologna student
secretary", so it may be due in early January. Confirm the exact date in week 1.

---

## Week 1 (23-29 Nov): decisions and backup

- [ ] Email Prof. Sezerman about four things:
  - keep the graph neural network, or agree a new title (the current title promises one and there is no GNN code);
  - the dataset count filter (suggested: cf20_cf50);
  - that you will send a full draft on 18 January, and ask him to reserve time;
  - whether he wants the binder classification kept at all, now that the leak is known.
- [x] Back up code and notes with git from WSL and push. Never use `git add .` in this folder.
- [x] Leonardo access working (`LEONARDO_ACCESS.md`). Account `IscrC_DOMBO26`, 14,400 hours, valid to Aug 2027.
      Smoke test passed 25 Nov.
- [x] Environment question closed. `thesis_env` is gone from the laptop, but `cineca-ai/4.3.0` on Leonardo has
      python 3.11.6, xgboost 2.0.3, scikit-learn 1.4.1, torch 2.2.0 with CUDA. Nothing to rebuild.
- [ ] Move the pipeline to Leonardo: upload the working CSVs, port `best_model_oof.py` and the notebook's
      final cells to scripts that run under `sbatch`. Tree models go on the free `lrd_all_serial` partition,
      the CNN on `boost_usr_prod`.
- [ ] Rerun the logistic classifiers without `Y1` and `pep_ID` (about an hour). This tells you whether binder
      classification is worth keeping in the thesis.
- [ ] Write the chapter outline and agree it with your supervisor.

## Week 2 (30 Nov - 6 Dec): one clean pipeline, on Leonardo

Everything from here runs on the cluster, as scripts under `sbatch`, not as notebook cells. Tree models go on
`lrd_all_serial`, which is unaccounted, so none of this costs budget. See `LEONARDO_ACCESS.md`.

- [ ] Upload the dataset for the agreed count filter to `/leonardo_work/IscrC_DOMBO26/` via the datamover,
      and rebuild the feature table there so the cluster holds the single authoritative copy.
- [ ] Rebuild the split: test peptides 5+ mutations from training, plus a **fresh test set you never look at**
      until week 7. Write both to `$WORK` once, with a fixed seed, and never regenerate them.
- [ ] Write the pipeline as **one script** that does motif mining, feature selection and early stopping
      **inside the training folds only**, with similar sequences kept in the same fold. Every later experiment
      calls this script. Convert `best_model_oof.py`, whose current early stopping scores the fold it fits.
- [ ] Commit and push it. This is the first code that has to be reproducible for the thesis.
- [ ] Run `/code-review high` on that commit. Fold-boundary leakage is exactly what it catches, and it can only
      see committed code. Fix what it finds before any result depends on the pipeline.
- [ ] Writing: **Data chapter** (phage display, the four washes, count filters, how the split was built).

## Week 3 (7-13 Dec): the main model

- [ ] XGBoost for wash4 and COAM through the pipeline. This is your headline result.
- [ ] Nested out-of-fold run to confirm or correct the R² of 0.273. You flagged this yourself on 24 June.
- [ ] The binder classifiers, if week 1 showed they work without `Y1` and `pep_ID`.
- [ ] Keep every `.out` file and job ID. On a cluster the SLURM logs are your lab notebook: they record which
      code, which data and which settings produced each number, which is what you will need in January.
- [ ] If a run exceeds the 4-hour `lrd_all_serial` walltime, split it into one job per fold or per feature mode
      (a SLURM array) rather than moving to a paid partition. 200 trees took 5.4 s on 8 cores, so this should
      have plenty of headroom.
- [ ] Writing: **Methods chapter** (features, sequential hazard model, weighting, cross-validation).

## Week 4 (14-20 Dec): the comparison models

- [ ] CNN with a proper validation split instead of choosing the best epoch on the test set.
- [ ] Graph neural network, only if you kept it in week 1. Keep it small: a basic message-passing model over the
      12 residues is enough to answer "does a graph representation help?".
- [ ] Finish the Methods chapter.

## Week 5 (21-27 Dec): lighter week

- [ ] Count-aware target: binomial or beta-binomial, or empirical-Bayes shrinkage for low-count peptides. Your
      own results point here (R² rises from 0.19 to 0.42 across read-count quartiles).
- [ ] Start **Results**, using the numbers you already have.

## Week 6 (28 Dec - 3 Jan): interpretation

- [ ] Motif enrichment with odds ratios, FDR correction and a minimum count, replacing the "5% here, under 5%
      elsewhere" rule.
- [ ] The count-stratified R² table.
- [ ] Residue and position analysis for the interpretability part of the aims.

## Week 7 (4-10 Jan): evaluate once, then stop

- [ ] Score every final model on the held-out test set. **Once.** No tuning after this.
- [ ] Produce all figures and tables in final form.
- [ ] Third report, if the secretary confirmed this date.
- [ ] **Freeze experiments on 10 January.**

## Week 8 (11-17 Jan): write the core

- [ ] Results chapter.
- [ ] Discussion: wash2 and wash3 as genuine negative results, the read-count limit, extrapolation to distant
      sequences, what the motifs do and do not show.
- [ ] Conclusions and Future work (mutation-aware features, solvent/stage features, alpha/beta propensity, the
      language-model design idea from February).

## 18 January: full draft to Prof. Sezerman

## Week 9 (18-24 Jan): while he reads

- [ ] Introduction and Background.
- [ ] Abstract.
- [ ] References, figure captions, table numbering.
- [ ] Appendix: ablation tables, feature lists.

## Week 10 (25-31 Jan): corrections

- [ ] Act on the supervisor's comments.
- [ ] Full read-through for consistency: every number in the text must match the tables.
- [ ] Check that no result from a test set used for model selection is presented as a final figure.
- [ ] Formatting to the Bologna template, plagiarism check if required.

## 1-4 Feb: delivery

- [ ] Final PDF, correct title page, signatures.
- [ ] Clean the GitHub repository (it is cited on the last slide of your proposal) and check it is private or
      intentionally public.
- [ ] Deliver on 4 February.
- [ ] Then: presentation slides.

---

## If you fall behind

Cut in this order:

1. Graph neural network (only if the supervisor agrees to a title change).
2. Count-aware target model.
3. CNN comparison.
4. Binder classification.

XGBoost with honest validation, plus the motif interpretation, is enough for a complete thesis. A smaller,
correct thesis beats a larger one with leaked validation.

## Do not

- **Do not "Run All" `wash_pred.ipynb` or `feats_impl.ipynb`.** Both overwrite the root
  `peptide_features_*.parquet` files, which the current code cannot rebuild.
- Do not report the 23 March R² of about 0.98. It was never reproduced.
- Do not touch the fresh test set before week 7.
