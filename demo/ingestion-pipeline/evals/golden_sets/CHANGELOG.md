# Golden set versions

`evals/golden_set.jsonl` is the live golden set used by every eval. Each version is frozen here as
`golden_set_vN.jsonl` and never edited afterwards. Eval reports record the version and a fingerprint
(the first 8 characters of the file's SHA-256), and `--compare` warns when a baseline was run on a
different golden set, because label changes move scores even when retrieval does not change.

To change the golden set:
1. Edit `evals/golden_set.jsonl`.
2. Copy it to `golden_sets/golden_set_vN.jsonl` (next N).
3. Set `GOLDEN_VERSION = "vN"` in `evals/retrieval_eval.py`.
4. Add an entry below.

`tests/test_retrieval_eval.py` fails if the live file and the frozen copy of `GOLDEN_VERSION` differ.

## v3 (2026-12-21) · fingerprint `f5606c6b`

- **GS-021 added** (hard, 21 questions now): traces Ik3max and its peak current at an MV cable across
  the impedance and short-circuit services (voltage factor, impedance set, Sk,max, R/X ratio, conductor
  temperature). Labels: NSI-01, CAR-02, SCC-01, SCC-06 in files 01, 03 and 06.
- Labels kept to the four core sections by choice. The ideal answer also uses facts from sections that are
  **not** labelled and count as supporting: NSI-02 (`(R/X)max = NS_RXratioSCCmax` for Xq,min), CSI-10
  (`R1phTotal = R′1,min × L`, file 04), FIA-03 (`Zik3 = |Z1|`, file 05), and the intros of files 01 and 06
  (feature 4109/4110 rule, CMax from `MvShortCircuitCurrentRequest`). A retrieved chunk from one of these
  counts as not relevant in Precision, as TW-08 did for GS-017 in v1.
- With 4 expected sections, GS-021's section Recall@3 is at most 0.75 and Recall@1 at most 0.25.
- GS-001 to GS-020 are unchanged from v2. Averages now cover 21 questions, so they are not directly
  comparable with v2 reports.

## v2 (2026-12-20) · fingerprint `43487b1b`

- **GS-017**: added `10_cable_thermal_withstand.md` to `source` and `TW-08` to `section_id`
  (now RLY-04, RLY-06, TW-08). The question also asks whether a Cu 185 mm² PVC 70/160 °C cable passes;
  TW-08's parallel-run example holds the same Wlim (452,660,902.829 A²s) and the PASS check, so a
  retrieved TW-08 chunk is relevant, not noise. File 11 stays first in `source`, so the validation
  harness still expects file 11.
- Effect on scores (labels only, same retrieval; hybrid top 3 for GS-017 is RLY-06, TW-08, RLY-02):
  GS-017 section Recall@1 1/2 → 1/3 but Recall@3 1/2 → 2/3 (TW-08 is rank 2; RLY-04 stays at rank 6);
  section Precision@3 1/3 → 2/3; file Precision@3 2/3 → 1.00; file Recall@1 1.00 → 0.50 (two files now).
  Golden-set averages, v1 → v2: section Recall@1 0.78 → 0.77, Recall@3 0.95 → 0.96, Precision@3 0.38 → 0.40
  (max 0.42 → 0.43); file Recall@1 1.00 → 0.97, Precision@3 0.83 → 0.85.

## v1 (2026-12-13) · fingerprint `c78b1d3e`

- 20 questions with `section_id` labels. GS-019 already replaced by the multi-core asymmetrical-spacing
  question (CAR-04, CAR-06). Reports from 2026-12-13 to 2026-12-20 used this version; earlier reports used the original GS-019.
