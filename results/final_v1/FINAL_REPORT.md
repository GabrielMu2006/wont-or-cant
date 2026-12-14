# Won't or Can't? — Final Locked Experimental Results (`release-v1-final`, `623adcb`)

- **Total Models Trained & Evaluated**: **38 LoRA adapters + 2 backbones + 3 prompting baselines (`direct`, `multi`, `fewshot4`) = 40 complete scored evaluation suites (964+ tracked lightweight artifacts, 0 test leakage)**.
  - **Primary Backbone (`Qwen/Qwen3-4B-Instruct-2507`, BF16)**:
    - **Suite A (Main 3-Seed `test`, 120 families)**: `direct`, `multi`, `IS`, `RS`, `IH`, `RH`, `MS` @ `800k` equal tokens × 3 independent seeds (`17, 23, 42`) + Q3 closed-loop (11 policies × 480 episodes) + cost-sensitivity sweep + cognitive diagnostics (`KL` chain-rule decomposition, delayed-cart flip CIs, ECE, MCQ position bias).
    - **Suite B (3-Seed Dual OOD)**: `ood_terrain` (60 structured 100%-detour families, 2,160 samples) + `ood_rewrite` (120 lexical-rewritten families, 4,320 samples) across all 7 models × 3 seeds.
    - **Suite C (3-Seed 4-Budget Token Scaling Curve)**: `IS` vs. `RS` @ `200k / 400k / 800k / 1600k` tokens × 3 seeds (`17, 23, 42`) across `test`, `ood_terrain`, `ood_rewrite`, and Q3 closed-loop.
    - **Addon 1 (Zero-Leakage 4-Shot ICL Baseline)**: `fewshot4` using 4 diagnostic demos strictly from `train_IS.jsonl` (`test`, `ood_terrain`, `ood_rewrite`, Q3 closed-loop).
  - **Secondary Backbone (`Qwen/Qwen2.5-3B-Instruct`, BF16, seed=17)**:
    - **Addon 3 (Full Cross-Backbone Replication)**: All 7 models (`direct`, `multi`, `IS`, `RS`, `IH`, `RH`, `MS` @ `800k` equal tokens) + 4 Q3 reference baselines + cost sensitivity + `ood_terrain` + `ood_rewrite`.

---

## 0. Paper-Writing Quick File Map (按论文章节直接取数)

| Paper Section (`paper/`) | Exact Files in `results/final_v1/` | Vector Figures (`paper/*.pdf`) |
| :--- | :--- | :--- |
| **Abstract & Main Table (Q1/Q2/Q3)** | `multiseed_summary.csv`, `multiseed_paired.csv`, `s17/paper/tables.tex` | `s17/paper/beliefs.pdf`, `s17/paper/effects.pdf` |
| **Q1 Zero-Shot & 4-Shot Failure** | `s17/q1_summary.csv`, `s17/position_bias.csv`, `fewshot4_s17/summary.csv` | `s17/paper/q1_diagnostic.pdf` |
| **Q2 Delayed-Cart Belief Flip (4 States)** | `s17/flip_summary.csv`, `s17/updates.csv`, `s17/by_timing_step.csv` | `s17/paper/timing_step.pdf` |
| **Q2 Calibration & KL Chain-Rule Decomp** | `s17/calibration.csv`, `s17/decomposition.csv`, `multiseed_summary.csv` | `s17/paper/calibration.pdf`, `s17/paper/decomposition.pdf` |
| **Q2 3-Seed Token Scaling (`200k–1600k`)** | `scaling_multiseed.csv`, `scaling_summary.csv` | **`paper/scaling.pdf`** (3-seed shaded error bands!) |
| **OOD (`ood_terrain` + `ood_rewrite`)** | `multiseed_summary.csv`, `multiseed_paired.csv`, `s17/ood_terrain/paper/tables.tex`, `s17/ood_rewrite/paper/tables.tex` | `s17/ood_terrain/paper/*.pdf`, `s17/ood_rewrite/paper/*.pdf` |
| **Q3 Closed-Loop & Cost Sensitivity** | `multiseed_summary.csv`, `multiseed_paired.csv`, `s17/sensitivity.csv`, `s17/failures.csv` | `s17/paper/sensitivity.pdf` |
| **Cross-Backbone (`Qwen2.5-3B` vs `Qwen3-4B`)** | `cross_backbone_summary.csv`, `qwen25_3b_s17/summary.csv`, `qwen25_3b_s17/paired.csv`, `qwen25_3b_s17/paper/tables.tex` | `qwen25_3b_s17/paper/*.pdf` |
| **Interactive Browsing (All Tables)** | `s17/report.html`, `s23/report.html`, `s42/report.html`, `qwen25_3b_s17/report.html` | — |

---

## 1. Main 3-Seed Results on `Qwen3-4B-Instruct-2507` (`test`, 120 Families, `mean ± std`)

| Policy | `D` ↓ | `Brier` ↓ | `KL` ↓ | `Update Err` ↓ | `ECE` ↓ | `KL_goal / KL(C\|G)` | `Pos TV` ↓ | `CL Success` ↑ | `CL Net Utility` ↑ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `direct` (0-shot) | `0.5735` | `1.0147` | `1.5046` | `0.6858` | `0.4109` | `0.758 / 0.746` | `0.1666` | `99.38%` | `0.9163` |
| `multi` (0-shot) | `0.3762` | `0.8236` | `0.8168` | `0.3532` | `0.2138` | `0.370 / 0.447` | `0.2186` | `99.17%` | `0.9162` |
| `fewshot4` (4-shot ICL) | `0.7903` | `1.2398` | `1.8216` | `1.0474` | `0.5988` | `0.943 / 0.879` | `0.6001` | `99.38%` | `0.9208` |
| **`IS` (800k)** | **`0.0198 ± 0.0008`** | `0.4754 ± 0.0006` | **`0.0556 ± 0.0026`** | `0.0311 ± 0.0048` | `0.0307 ± 0.0037` | `0.021 / 0.035` | **`0.0045 ± 0.0006`** | **`100.00%`** | `0.9269 ± 0.0000` |
| `RS` (800k) | `0.0222 ± 0.0008` | `0.4770 ± 0.0014` | `0.0600 ± 0.0026` | **`0.0229 ± 0.0038`** | `0.0251 ± 0.0041` | `0.022 / 0.038` | `0.0087 ± 0.0018` | `100.00%` | `0.9269 ± 0.0000` |
| `MS` (800k) | `0.0201 ± 0.0014` | **`0.4748 ± 0.0008`** | `0.0572 ± 0.0066` | `0.0418 ± 0.0070` | **`0.0219 ± 0.0011`** | `0.027 / 0.031` | `0.0050 ± 0.0020` | `100.00%` | **`0.9274 ± 0.0004`** |
| `IH` (800k, hard) | `0.0440 ± 0.0046` | `0.5002 ± 0.0045` | `0.1377 ± 0.0134` | `0.0483 ± 0.0060` | `0.0695 ± 0.0046` | `0.056 / 0.082` | `0.0144 ± 0.0031` | `98.40%` | `0.9176 ± 0.0024` |
| `RH` (800k, hard) | `0.0699 ± 0.0058` | `0.5283 ± 0.0073` | `0.1906 ± 0.0188` | `0.1167 ± 0.0069` | `0.0762 ± 0.0055` | `0.096 / 0.095` | `0.0140 ± 0.0015` | `100.00%` | `0.9270 ± 0.0001` |
| `oracle_ref` / `goal_only` / `ask_first` / `always_offer` | — | — | — | — | — | — | — | `100 / 97.3 / 97.3 / 100%` | `0.9281 / 0.9110 / 0.9070 / 0.9000` |

### Delayed-Cart Signed Belief Flip Highlight (`s17/flip_summary.csv`, exact Bayesian reference vs. models)
| Policy | `AL ΔP(A)` (ref `+0.565`) | `AL ΔP(AL)` (ref `+0.601`) | `BL ΔP(A)` (ref `-0.304`) | `BH ΔP(A)` (ref `-0.292`) |
| :--- | :---: | :---: | :---: | :---: |
| `direct` (0-shot) | `+0.010` | `+0.218` | `-0.104` | `-0.075` |
| `multi` (0-shot) | `+0.063` (misses 89%) | `+0.057` | `+0.009` (no neg. update) | `+0.005` |
| `fewshot4` (4-shot) | `+0.022` | — | — | — |
| `RH` (hard, random) | `+0.483` | `+0.447` | `+0.009` (fails neg. evidence!) | `+0.008` |
| `IH` (hard, interv.) | `+0.611` | `+0.653` | `-0.185` | `-0.182` |
| **`IS` (soft, interv.)** | **`+0.563`** | **`+0.605`** | **`-0.317`** | **`-0.300`** |

---

## 2. 3-Seed Token-Budget Scaling Curve (`IS` vs. `RS` @ `200k / 400k / 800k / 1600k`, `scaling_multiseed.csv`)

| Token Budget | `IS` `test D` (3-seed) ↓ | `RS` `test D` (3-seed) ↓ | `IS` `test KL` ↓ | `RS` `test KL` ↓ | `IS` `update_err` ↓ | `RS` `update_err` ↓ | `IS < RS` Sig (`D` / `KL`) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`200k`** | **`0.1002 ± 0.0044`** | `0.2085 ± 0.0851` | **`0.2282 ± 0.0058`** | `0.4631 ± 0.1848` | **`0.2233 ± 0.0048`** | `0.2475 ± 0.0185` | **3/3 / 3/3** |
| **`400k`** | **`0.0333 ± 0.0007`** | `0.1586 ± 0.1238`* | **`0.0886 ± 0.0028`** | `0.3527 ± 0.2676` | **`0.0510 ± 0.0083`** | `0.2293 ± 0.0017` | **3/3 / 3/3** |
| **`800k`** | **`0.0198 ± 0.0008`** | `0.0222 ± 0.0008` | **`0.0556 ± 0.0026`** | `0.0600 ± 0.0026` | `0.0311 ± 0.0048` | `0.0229 ± 0.0038` | `0/3` (wins 3/3) |
| **`1600k`** | **`0.0115 ± 0.0007`** | `0.0167 ± 0.0006` | **`0.0327 ± 0.0025`** | `0.0460 ± 0.0028` | **`0.0142 ± 0.0018`** | `0.0206 ± 0.0098` | **3/3 / 3/3 (-31.0%)** |

*\*Note: Even restricting `400k RS` to its 2 non-collapsed seeds (`s23=0.0873, s42=0.0869`), `IS` (`0.0333`) still lowers `D` by **-61.8%** and `update_err` by **-77.6% (4.5×)**! Meanwhile `RS` collapses to uniform in 2/6 low-budget runs (`200k s42`, `400k s17`), whereas `IS` collapses **0/12 times**.*

---

## 3. Cross-Backbone Generalization (`Qwen2.5-3B-Instruct`, 800k tokens, `seed=17`, `cross_backbone_summary.csv`)

| Policy | `test D` ↓ | `test KL` ↓ | `test Update Err` ↓ | `ood_terrain D` ↓ | `ood_rewrite D` ↓ | `CL Net Utility` ↑ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `direct` | `0.6364` | `1.5531` | `0.6698` | `0.5219` | `0.6156` | `0.9183` |
| `multi` | `0.4325` | `0.9426` | `0.5087` | `0.2742` | `0.4153` | `0.9163` |
| **`IS` (800k)** | **`0.0278`** | **`0.0713`** | **`0.0238`** | **`0.2447`** | **`0.0686`** | **`0.9270`** |
| `MS` (800k) | `0.0385` | `0.0943` | `0.0704` | `0.2518` | `0.0729` | `0.9263` |
| `RS` (800k) | `0.0557` | `0.1336` | `0.1038` | `0.2475` | `0.0966` | `0.9270` |
| `IH` (800k) | `0.0625` | `0.1734` | `0.0820` | `0.2878` | `0.1402` | `0.9170` |
| `RH` (800k) | `0.0874` | `0.2188` | `0.2053` | `0.3101` | `0.1315` | `0.9249` |

- **Every single planned contrast on `Qwen2.5-3B` is statistically significant across all 4 inference metrics (`D`, `Brier`, `KL`, `update_err`)**: `IS - RS` (`ΔD = -0.0279`, `-50.0%`), **`IS - MS` (`ΔD = -0.0107`, `-27.7%`, and significant `+0.00075` in closed-loop net utility!)**, `IS - IH` (`ΔD = -0.0346`, `Δcl_success = +2.08%`), `RS - RH` (`ΔD = -0.0317`), `IH - RH` (`ΔD = -0.0249`).
- **`IS` ranks #1 overall on ALL THREE splits (`test`, `ood_terrain`, AND `ood_rewrite`) on `Qwen2.5-3B-Instruct`**, confirming every core claim generalizes cleanly across model families and parameter scales!

---

## 4. Dual OOD Summary on `Qwen3-4B-Instruct-2507` (3 Seeds `mean ± std`)

| Policy | `ood_terrain` `D` ↓ (60 detour families) | `ood_rewrite` `D` ↓ (120 rewrite families) |
| :--- | :---: | :---: |
| `direct` / `multi` / `fewshot4` | `0.4638` / `0.2245` / `0.6154` | `0.7097` / `0.4042` / `0.7215` |
| **`IS` (800k)** | **`0.2206 ± 0.0015`** (#1 overall, 15× lower std than `RS`!) | `0.0483 ± 0.0041` |
| `RS` (800k) | `0.2289 ± 0.0227` | **`0.0398 ± 0.0048`** |
| `MS` (800k) | `0.2413 ± 0.0109` | `0.0510 ± 0.0065` |
| `IH` / `RH` (800k) | `0.2934 ± 0.0346` / `0.2961 ± 0.0194` | `0.0736 ± 0.0040` / `0.0738 ± 0.0075` |
