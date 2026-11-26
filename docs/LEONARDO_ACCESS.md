# Leonardo (CINECA) access and job setup

Written 25 Nov 2026 for this machine: Windows 11 + WSL Ubuntu 24.04 (user `mimmo`), OpenSSH 9.6 in WSL and
9.5 on Windows. Your code and conda live in WSL, so **do everything from WSL**.

Sources: the CINECA access page <https://docs.hpc.cineca.it/general/access.html> and the training deck on your
Desktop (`User Help Guide for Leonardo usage_LD.pdf`, March 2024). The deck explains SLURM and filesystems but
**not** the two-factor login, which is the part that blocks a first connection.

## How login actually works

There is no password login. You run a smallstep client that opens a browser, you authenticate with username,
password and a 6-digit code, and it puts a **short-lived SSH certificate (12 hours)** into your ssh-agent.
Only then does `ssh` work. After 12 hours, or after a reboot, you repeat the one command.

I cannot do the authentication steps for you: the password and the OTP are yours to type.

---

## A. One-time setup

### A1. Portal, password and OTP app

1. Go to <https://sso.hpc.cineca.it> and sign in with your CINECA username and the password emailed to you.
2. Verify your email (CINECA sends "CINECA HPC Single Sign-On: Verify Your Email").
3. Set a new password.
4. Register an OTP app (FreeOTP, Google Authenticator or similar). The entry appears as `CINECA HPC: <username>`.
5. **Save the recovery codes.** Without them, a lost phone means a support ticket to superc@cineca.it.

### A2. Install the smallstep client in WSL

Do **not** run `sudo apt install step`. That installs unrelated software; the CINECA page warns about it
explicitly. Download the `.deb` from the releases page instead:

Open a WSL terminal (`wsl -d Ubuntu`) and run these there. Pasting them through
`wsl -e bash -lc "..."` from PowerShell mangles the quoting.

```bash
cd /tmp
curl -fLO https://github.com/smallstep/cli/releases/download/v0.31.0/step-cli_amd64.deb
sudo dpkg -i step-cli_amd64.deb
which step && step version
```

Notes:

- Each release publishes **two** amd64 packages: a versioned one whose filename includes a Debian revision,
  `step-cli_0.31.0-1_amd64.deb`, and the unversioned alias `step-cli_amd64.deb` used above. Guessing
  `step-cli_0.31.0_amd64.deb`, without the `-1`, gives a 404.
- Keep `-f` on `curl`. Without it a 404 is saved as a 9-byte "Not Found" file and `dpkg` then fails with
  "unexpected end of file in archive magic version number".
- For a newer release, change `v0.31.0` in the URL and check the current tag at
  <https://github.com/smallstep/cli/releases>.

### A3. Bootstrap against the CINECA certificate authority

```powershell
wsl -d Ubuntu -e bash -lc "step ca bootstrap --ca-url=https://sshproxy.hpc.cineca.it --fingerprint 2ae1543202304d3f434bdc1a2c92eff2cd2b02110206ef06317e70c1c1735ecd"
```

**Check that fingerprint against <https://docs.hpc.cineca.it/general/access.html> before you run it.** It is the
value that makes the trust decision, I am copying it from a fetched page, and you should not take a CA
fingerprint from a third party, including me, without confirming it at the source.

It should report that the root certificate was saved under `~/.step/certs/root_ca.crt`.

### A4. Keep the agent alive between WSL shells (optional but worth it)

Without an agent, `step ssh login` fails with "error connecting with ssh-agent: dial unix: missing address"
and `ssh-add -l` with "Could not open a connection to your authentication agent". The server then closes the
connection straight after the host key check, because ssh has no certificate to offer.

For one shell, `eval $(ssh-agent)` is enough. To keep one agent across all WSL terminals, append this to
`~/.bashrc`:

```bash
# CINECA 2FA: reuse one ssh-agent across WSL shells
[ -f ~/.bash_agent ] && . ~/.bash_agent >/dev/null 2>&1
ssh-add -l >/dev/null 2>&1
if [ $? -eq 2 ]; then
  ssh-agent > ~/.bash_agent
  . ~/.bash_agent >/dev/null 2>&1
fi
```

The exit code matters: `ssh-add -l` returns 2 when no agent is reachable, and 1 when an agent is running but
holds no certificate yet. Testing for 2 reuses the running agent instead of spawning a new one per terminal.

The CINECA page publishes a similar snippet that also re-runs the login when no valid certificate is found.

---

## B. Every working session

In a WSL terminal:

```bash
step ssh login '<your-email>' --provisioner cineca-hpc
ssh dzianni0@login.leonardo.cineca.it
```

Use the **email address** registered with CINECA for `step`, and the **username** `dzianni0` for `ssh`.
A browser opens: username, password, then the 6-digit code.

Check the certificate at any time with `ssh-add -L` or `step ssh list`.

First things to run on the cluster:

```
saldo -b          # your accounts, budget and expiry date - you need the account name for every job
cindata           # your disk areas, usage and quotas
```

`saldo -b` gives the string for `#SBATCH --account=`. Without a valid account with budget, login itself can be
refused and jobs certainly will be.

### Your account, as of 25 November 2026

| | |
|---|---|
| Username | `dzianni0` |
| Account | `IscrC_DOMBO26` |
| Budget | 14,400 local hours, **0 consumed** |
| Valid | 23 Nov 2026 to **23 Aug 2027** — well past the 4 February deadline |
| `$HOME` | `/leonardo/home/userexternal/dzianni0` — 50 GB |
| `$WORK` | `/leonardo_work/IscrC_DOMBO26` — 1 TB |
| `$SCRATCH` | `/leonardo_scratch/large/userexternal/dzianni0` — no quota, wiped after 40 days |
| fast scratch | `/leonardo_scratch/fast/IscrC_DOMBO26` — 1 TB |
| `$PUBLIC` | `/leonardo/pub/userexternal/dzianni0` — 50 GB |

What 14,400 hours buys on Booster, where 1 GPU bills as 8 CPUs:

- 1,800 hours on a single A100, or
- 450 hours of a full 4-GPU node.

That is far more than this thesis needs, so **cost is not a reason to cut experiments**. The nested
cross-validation and the small hyperparameter search from the 24 June notes are both easily affordable.

`saldo -b` reports the current cluster. For CPU work on the DCGP partition check `saldo -b --dcgp` as well,
since the standard-to-local hour conversion differs between the two (Booster 1:1, DCGP 1:10).

---

## C. If login fails

| Symptom | Cause and fix |
|---|---|
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | Several login nodes share one DNS name. The CINECA page gives a `ssh-keygen -R` + `ssh-keyscan` block for `login01/02/05/07-ext.leonardo.cineca.it`. Note it trusts whatever the scan returns. |
| `Permission denied (publickey)` | The certificate expired (12 h) or the agent was lost. Run the `step ssh login` command again. |
| `step: command not found` | New shell without the agent snippet, or the `.deb` did not install. Check `step version`. |
| Browser does not open | In WSL, copy the URL that `step` prints into Windows Chrome manually. |
| Login works, jobs rejected | No budget on the account, or wrong `--account`. Check `saldo -b`. |

---

## D. Where to put the data

| Area | Size | Lifetime | Use it for |
|---|---|---|---|
| `$HOME` | 50 GB per user | permanent | code, conda env, job scripts |
| `$WORK` | 1 TB per account | permanent | datasets, model outputs you keep |
| `$SCRATCH` | no quota | **deleted after 40 days** | big intermediate files, checkpoints |
| `$PUBLIC` | 50 GB | permanent | things you share |

**Do not upload the whole thesis folder.** It is 29 GB and 25.8 GB of that is the old Random Forest `.joblib`
files, which you do not need on the cluster. What is worth copying is small:

- `peptide_features_train.parquet` and `..._test.parquet` — about 12 MB together
- the working CSVs (`pep_nolog_sum_cf20_cf200_*.csv`, `test_peptides_hamming_5_to_8.csv`) — about 8 MB
- `dataset/` only if you move to a looser count filter; `cf20_cf50` is roughly 280 MB, `cf1` is 575 MB
- your code: notebooks and `.py` files

Transfers longer than 10 minutes must go through the datamover, because login nodes kill processes after
10 minutes of CPU time. The datamover host follows the pattern `data.<cluster>.cineca.it`:

From a WSL terminal (the quoting breaks if you push this through `wsl -e bash -lc` from PowerShell):

```bash
cd "/mnt/c/Users/mimmo/unibo/OneDrive - Alma Mater Studiorum Università di Bologna/thesis_bo"
rsync -PravzHS peptide_features_train.parquet peptide_features_test.parquet \
  dzianni0@data.leonardo.cineca.it:/leonardo_work/IscrC_DOMBO26/
```

The datamover needs absolute paths: `$HOME` and `$WORK` are not defined there, so write
`/leonardo_work/IscrC_DOMBO26/` in full.

---

## E. Running your models

### Partitions that matter for you

| Partition / QoS | Limits | Notes |
|---|---|---|
| `lrd_all_serial` | 8 cores, 30 GB, 4 h | **not accounted, costs nothing.** Ideal for data prep and small XGBoost runs |
| `boost_usr_prod` | up to 32 nodes, 24 h | 4 × A100 64 GB per node. For the CNN and the GNN |
| `boost_qos_dbg` | 2 nodes, 30 min | high priority, use it to debug a script before a real run |
| `dcgp_usr_prod` | up to 16 nodes, 24 h | 112 CPU cores per node, no GPU. For XGBoost and Random Forest |

Cost: on Booster, 1 GPU counts as 8 CPUs, and you are billed the **maximum** of requested CPUs, GPUs and memory.
Asking for a whole GPU node for 2 hours costs 64 CPU-hours whether or not you use it.

### A GPU job (CNN, GNN)

```bash
#!/bin/bash
#SBATCH --job-name=cnn_wash4
#SBATCH --output=%x.%j.out
#SBATCH --error=%x.%j.err
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=8
#SBATCH --gpus-per-node=1
#SBATCH --mem=64000
#SBATCH --time=02:00:00
#SBATCH --partition=boost_usr_prod
#SBATCH --account=IscrC_DOMBO26

module load profile/deeplrn
module load cineca-ai/<version>

python dilated_CNN_temp_motif.py
```

One GPU is right for your models: they are small, and `--gpus-per-node=4` would cost four times as much for no
gain. Test with `--qos=boost_qos_dbg --time=00:30:00` first.

### A CPU job (XGBoost, Random Forest, motif mining)

```bash
#!/bin/bash
#SBATCH --job-name=xgb_oof
#SBATCH --output=%x.%j.out
#SBATCH --error=%x.%j.err
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=32
#SBATCH --time=04:00:00
#SBATCH --partition=dcgp_usr_prod
#SBATCH --account=IscrC_DOMBO26

export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
python best_model_oof.py
```

Commands: `sbatch script.sh`, `squeue --me`, `scontrol show job <id>` (says why a job is waiting),
`scancel <id>`, `sacct` for finished jobs.

### Python environment on Leonardo

**Nothing to build.** `thesis_env` is gone from the laptop, but it is not needed: the `cineca-ai` module
already carries everything this project uses. Verified by the smoke test on 25 Nov 2026 (job 65257390):

```
module load profile/deeplrn
module load cineca-ai/4.3.0
```

gives, on CUDA 12.1 with cuDNN and NCCL auto-loaded:

| | |
|---|---|
| python | 3.11.6 |
| numpy | 1.26.4 |
| pandas | 2.2.1 |
| pyarrow | 15.0.2 |
| scikit-learn | 1.4.1.post1 |
| xgboost | 2.0.3 |
| torch | 2.2.0a0 (CUDA build) |

So XGBoost, Random Forest and the CNN all run as-is. Check `scipy` and `matplotlib` before porting
`measure_spearman_coam.py` and the plotting cells; if anything is genuinely missing, layer a venv on top rather
than installing a new conda:

```
python -m venv ~/thesis_env --system-site-packages
source ~/thesis_env/bin/activate
pip install <the missing package>
```

### Measured speed

200-tree XGBoost, 58,579 rows × 977 features: **5.4 seconds on 8 cores** of the free serial partition.

That makes the whole tree-model side of the thesis essentially free. A 5-fold out-of-fold run over several
feature modes is minutes to a couple of hours on `lrd_all_serial`, which costs no budget. Keep the 14,400-hour
allocation for the CNN and the GNN, which need `boost_usr_prod`.

Watch only the two `lrd_all_serial` limits: **8 cores and 4 hours**. If nested cross-validation outgrows the
walltime, split it into one job per fold or per feature mode rather than moving to a paid partition.

---

## F. Before the first real job

- [ ] Complete A1-A3 and connect once.
- [ ] `saldo -b` — note the account name and its expiry date. If the budget expires before 4 February, say so to
      your supervisor now.
- [ ] `cindata` — confirm the `$WORK` quota.
- [ ] Copy the parquet features and one script; run a 10-minute job in `lrd_all_serial` to prove the chain works.
- [ ] Only then move the real workload.

Login nodes have no GPUs and a 10-minute CPU limit, so never run training there, not even a quick test.
