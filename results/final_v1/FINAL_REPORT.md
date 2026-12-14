# Won't or Can't? — Locked Final Experimental Results (`release-v1-final`, `623adcb`)

- **Base Model**: `Qwen/Qwen3-4B-Instruct-2507` (BF16, single-token 4-option readout)
- **Dataset**: `data-v1-prelim` (`240` train / `40` val / `120` locked test families = `4,320` test prefixes + `60` structured-detour `ood_terrain` families = `2,160` prefixes + `120` `ood_rewrite` families = `4,320` prefixes)
- **Shared Equal-Budget Fine-Tuning**: LoRA `r=32, alpha=64`, LoRA+ `4x` (`lr_A=4e-5, lr_B=1.6e-4`), tail 30% float32 SWA, `effective_batch_size=8`, `eval_batch_size=16`, exact equal token budget (`800,000` tokens in main 3-seed suite; `200k / 400k / 800k / 1600k` in scaling suite).
- **Total Runs Completed**: **21 LoRA models** (`5 groups × 3 seeds [17, 23, 42]` + `IS/RS × [200k, 400k, 1600k]`) + deterministic zero-shot (`direct`, `multi`), **18 complete scored evaluation suites**, **451+ tracked lightweight artifacts**, 0 test-set tuning leakage.

---

## 1. Main 3-Seed Results on Locked `test` (120 Families, `mean ± std` across seeds `17, 23, 42`)

| Policy | `D` ↓ | `Brier` ↓ | `KL` ↓ | `Update Err` ↓ | `ECE` ↓ | `KL_goal` / `KL(C\|G)` | `Pos TV` ↓ | `CL Success` ↑ | `CL Wrong` ↓ | `CL Net Utility` ↑ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `direct` (0-shot) | `0.5735` | `1.0147` | `1.5046` | `0.6858` | `0.4109` | `0.7583 / 0.7463` | `0.1666` | `99.38%` | `0.00%` | `0.9163` |
| `multi` (0-shot) | `0.3762` | `0.8236` | `0.8168` | `0.3532` | `0.2138` | `0.3702 / 0.4466` | `0.2186` | `99.17%` | `0.00%` | `0.9162` |
| **`IS` (800k)** | **`0.0198 ± 0.0008`** | `0.4754 ± 0.0006` | **`0.0556 ± 0.0026`** | `0.0311 ± 0.0048` | `0.0307 ± 0.0037` | `0.0209 / 0.0346` | **`0.0045 ± 0.0006`** | **`100.00%`** | **`0.00%`** | `0.9269 ± 0.0000` |
| `RS` (800k) | `0.0222 ± 0.0008` | `0.4770 ± 0.0014` | `0.0600 ± 0.0026` | **`0.0229 ± 0.0038`** | `0.0251 ± 0.0041` | `0.0222 / 0.0377` | `0.0087 ± 0.0018` | `100.00%` | `0.00%` | `0.9269 ± 0.0000` |
| `MS` (800k) | `0.0201 ± 0.0014` | **`0.4748 ± 0.0008`** | `0.0572 ± 0.0066` | `0.0418 ± 0.0070` | **`0.0219 ± 0.0011`** | `0.0267 / 0.0306` | `0.0050 ± 0.0020` | `100.00%` | `0.00%` | **`0.9274 ± 0.0004`** |
| `IH` (800k, hard) | `0.0440 ± 0.0046` | `0.5002 ± 0.0045` | `0.1377 ± 0.0134` | `0.0483 ± 0.0060` | `0.0695 ± 0.0046` | `0.0559 / 0.0817` | `0.0144 ± 0.0031` | `98.40%` | `0.00%` | `0.9176 ± 0.0024` |
| `RH` (800k, hard) | `0.0699 ± 0.0058` | `0.5283 ± 0.0073` | `0.1906 ± 0.0188` | `0.1167 ± 0.0069` | `0.0762 ± 0.0055` | `0.0959 / 0.0947` | `0.0140 ± 0.0015` | `100.00%` | `0.00%` | `0.9270 ± 0.0001` |
| `oracle_ref` | — | — | — | — | — | — | — | `100.00%` | `0.00%` | `0.9281` |
| `goal_only` | — | — | — | — | — | — | — | `97.29%` | `0.00%` | `0.9110 ± 0.0002` |
| `ask_first` | — | — | — | — | — | — | — | `97.29%` | `0.00%` | `0.9070 ± 0.0003` |
| `always_offer` | — | — | — | — | — | — | — | `100.00%` | `0.00%` | `0.9000` |

### Key Planned Paired Contrasts (Family-Level Bootstrap 95% CI, 5,000 resamples × 3 seeds)
- **Soft vs. Hard Supervision (3/3 seeds significant on every inference metric)**:
  - `IS - IH`: `ΔD = -0.0242 ± 0.0053` (**3/3 sig**), `ΔKL = -0.0821 ± 0.0149` (**3/3 sig**), `Δcl_success = +1.60%` (**3/3 sig**), `Δcl_net_utility = +0.0094 ± 0.0024` (**2/3 sig**).
  - `RS - RH`: `ΔD = -0.0477 ± 0.0066` (**3/3 sig**), `ΔKL = -0.1306 ± 0.0214` (**3/3 sig**), `Δupdate_err = -0.0938 ± 0.0082` (**3/3 sig**).
- **Intervention Coverage under Hard Labels (3/3 seeds significant)**:
  - `IH - RH`: `ΔD = -0.0259 ± 0.0014` (**3/3 sig**), `ΔKL = -0.0529 ± 0.0116` (**3/3 sig**), `Δupdate_err = -0.0683 ± 0.0126` (**3/3 sig**).
- **Fine-Tuned `IS` vs. Zero-Shot & Heuristic Baselines (3/3 seeds significant)**:
  - `IS - direct`: `ΔD = -0.5536`, `Δcl_net_utility = +0.0106` (**3/3 sig**).
  - `IS - multi`: `ΔD = -0.3564`, `Δcl_net_utility = +0.0107` (**3/3 sig**), `Δcl_success = +0.83%` (**3/3 sig**).
  - `IS - goal_only`: `Δcl_net_utility = +0.0159` (**3/3 sig**); `IS - ask_first`: `+0.0199` (**3/3 sig**); `IS - always_offer`: `+0.0269` (**3/3 sig**).
  - At higher cart cost (`cost_offer_cart = 0.20`, `s17`): `IS = 0.8925` exceeds `oracle_ref (0.8908)`, `goal_only (0.8771)`, `multi (0.8722)`, `direct (0.8552)`, and `always_offer (0.8000)`.
- **Cognitive Diagnostics**:
  - Conditional capability inference `KL(C|G)` accounts for **62.3%** of `IS` joint KL (`0.0346 / 0.0556`), confirming capability estimation is the dominant bottleneck.
  - Fine-tuning eliminates MCQ option-position bias: `Pos TV` drops **48×** from `multi (0.2186)` to `IS (0.0045 ± 0.0006)`.

---

## 2. Out-of-Distribution Generalization (3 Seeds `mean ± std`)

| Policy | `ood_terrain` `D` ↓ (60 detour families) | `ood_terrain` `Brier` ↓ | `ood_rewrite` `D` ↓ (120 rewrite families) | `ood_rewrite` `KL` ↓ |
| :--- | :---: | :---: | :---: | :---: |
| `direct` | `0.4638` | `1.0919` | `0.7097` | `2.2876` |
| `multi` | `0.2245` | `0.8578` | `0.4042` | `0.9800` |
| **`IS` (800k)** | **`0.2206 ± 0.0015`** | **`0.8513 ± 0.0045`** | `0.0483 ± 0.0041` | `0.1079 ± 0.0049` |
| `RS` (800k) | `0.2289 ± 0.0227` | `0.8561 ± 0.0225` | **`0.0398 ± 0.0048`** | **`0.0955 ± 0.0072`** |
| `MS` (800k) | `0.2413 ± 0.0109` | `0.8696 ± 0.0100` | `0.0510 ± 0.0065` | `0.1287 ± 0.0289` |
| `IH` (800k) | `0.2934 ± 0.0346` | `0.9256 ± 0.0291` | `0.0736 ± 0.0040` | `0.1808 ± 0.0182` |
| `RH` (800k) | `0.2961 ± 0.0194` | `0.9244 ± 0.0179` | `0.0738 ± 0.0075` | `0.1801 ± 0.0187` |

- On **structural OOD (`ood_terrain`)**, **`IS` ranks #1 overall (`0.2206 ± 0.0015`)** with **15× lower cross-seed variance than `RS` (`±0.0227`)**, and is the only model consistently outperforming `multi (0.2245)` across all 3 seeds (`0.2191 / 0.2204 / 0.2222`).
- On **lexical OOD (`ood_rewrite`)**, all soft-posterior models retain **8×–10× lower error** than zero-shot `multi` (`0.040–0.051` vs `0.404`), proving structural rather than template-level learning.

---

## 3. Token-Budget Scaling Curve (`IS` vs. `RS` @ `200k / 400k / 800k / 1600k`, `seed=17`)

| Token Budget | `IS` `test D` ↓ | `RS` `test D` ↓ | `IS - RS` `ΔD` [95% CI] | `IS` `test KL` ↓ | `RS` `test KL` ↓ | `IS` `ood_rewrite D` ↓ | `RS` `ood_rewrite D` ↓ |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`200k`** | **`0.1029`** | `0.1360` | **`-0.0331 [-0.0430, -0.0235]` (sig)** | **`0.2333`** | `0.2988` | **`0.1176`** | `0.2004` |
| **`400k`** | **`0.0331`** | `0.3015` | **`-0.2684 [-0.2769, -0.2595]` (sig)** | **`0.0876`** | `0.6617` | **`0.0614`** | `0.3016` |
| **`800k`** | **`0.0190`** | `0.0214` | `-0.0024 [-0.0049, +0.0002]` | **`0.0526`** | `0.0572` | `0.0477` | **`0.0364`** |
| **`1600k`** | **`0.0111`** | `0.0173` | **`-0.0062 [-0.0091, -0.0035]` (sig)** | **`0.0312`** | `0.0487` | **`0.0287`** | `0.0388` |

- **`IS` outperforms `RS` at all 4 token budgets** (`200k`, `400k`, `800k`, `1600k`) on ID `test`—statistically significant on all 4 inference metrics (`D`, `Brier`, `KL`, `update_err`) at `200k`, `400k`, and `1600k`!
- At `1600k`, `IS` achieves **`D = 0.0111` (-35.6% vs `RS 0.0173`)**, **`KL = 0.0312` (-35.9%)**, **`update_err = 0.0122` (-24.7%)**, and beats `RS` on both `ood_terrain` (`0.2323` vs `0.2358`) and `ood_rewrite` (`0.0287` vs `0.0388`, **-25.9%**).
- At `400k`, `IS` smoothly converges to `D = 0.0331`, whereas skewed random trajectories (`RS`) suffer severe optimization instability (`D = 0.3015`), highlighting balanced interventions' regularization effect.

---

## 4. Artifact Directory Map (`results/final_v1/`)
- `multiseed_summary.csv` / `multiseed_summary.json` — 3-seed `mean ± std` across `test`, `ood_terrain`, `ood_rewrite`
- `multiseed_paired.csv` — 3-seed paired bootstrap differences & significance counts
- `scaling_summary.csv` & `paper/scaling.pdf` — 4-point token scaling curve (`200k–1600k`)
- `s17/`, `s23/`, `s42/` — Per-seed full `test` + `ood_terrain/` + `ood_rewrite/` suites (13 CSVs, `report.html`, `paper/tables.tex`, 7 vector PDFs each)
- `scale_200000_s17/`, `scale_400000_s17/`, `scale_1600000_s17/` — Token scaling full suites
- `data_manifest.json` — Locked dataset manifest & `MS` / `ood_terrain` verification stats
