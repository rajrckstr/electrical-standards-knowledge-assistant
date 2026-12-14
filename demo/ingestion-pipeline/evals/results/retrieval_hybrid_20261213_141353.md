# Retrieval eval — Hybrid — dense + BM25, RRF k=60, top 20 per list

Run 2026-12-13 14:13:53 · collection `md_calc_specs` · model `text-embedding-3-small` · golden set `golden_set.jsonl` (20 questions) · top 5 per question

Compared with baseline: **Dense — cosine similarity** (2026-12-13 14:13:49). ▲▼ = change vs baseline.

## Summary

| Level | Metric | k=1 | k=3 | k=5 |
|---|---|---:|---:|---:|
| Section | Hit@k | 0.90 | 1.00 | 1.00 |
| Section | Recall@k | 0.78 | 0.95 | 0.95 |
| File | Hit@k | 1.00 | 1.00 | 1.00 |
| File | Recall@k | 1.00 | 1.00 | 1.00 |

### By difficulty (section level)

| Difficulty | n | Hit@1 | Hit@3 | Hit@5 | Recall@1 | Recall@3 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| easy | 14 | 0.93 | 1.00 | 1.00 | 0.93 | 1.00 | 1.00 |
| medium | 4 | 0.75 | 1.00 | 1.00 | 0.38 | 0.75 | 0.75 |
| hard | 2 | 1.00 | 1.00 | 1.00 | 0.50 | 1.00 | 1.00 |

## Overview

Section level. ✓ = expected section. Click an ID to jump to its details.

| ID | Difficulty | Top-1 | Hit@1 | Recall@5 | Expected | Missing from top 5 | Change vs baseline |
|---|---|---|:---:|---:|---|---|---|
| [GS-001](#gs-001) | easy | MV-NSI-intro | ❌ | 1.00 | NSI-01 | — | — |
| [GS-002](#gs-002) | easy | NSI-04 ✓ | ✅ | 1.00 | NSI-04 | — | — |
| [GS-003](#gs-003) | easy | TRI-01 ✓ | ✅ | 1.00 | TRI-01 | — | — |
| [GS-004](#gs-004) | easy | CAR-02 ✓ | ✅ | 1.00 | CAR-02 | — | — |
| [GS-005](#gs-005) | easy | CAR-01 ✓ | ✅ | 1.00 | CAR-01 | — | — |
| [GS-006](#gs-006) | easy | CAR-01 ✓ | ✅ | 1.00 | CAR-01 | — | — |
| [GS-007](#gs-007) | easy | CSI-03 ✓ | ✅ | 1.00 | CSI-03 | — | — |
| [GS-008](#gs-008) | easy | CS-01 ✓ | ✅ | 1.00 | CS-01 | — | — |
| [GS-009](#gs-009) | easy | TW-02 ✓ | ✅ | 1.00 | TW-02 | — | — |
| [GS-010](#gs-010) | easy | TW-03 ✓ | ✅ | 1.00 | TW-03 | — | — |
| [GS-011](#gs-011) | easy | RLY-01 ✓ | ✅ | 1.00 | RLY-01 | — | — |
| [GS-012](#gs-012) | easy | RLY-03 ✓ | ✅ | 1.00 | RLY-03 | — | — |
| [GS-013](#gs-013) | easy | PD-01 ✓ | ✅ | 1.00 | PD-01 | — | — |
| [GS-014](#gs-014) | easy | TRI-01 ✓ | ✅ | 1.00 | TRI-01 | — | — |
| [GS-015](#gs-015) | medium | MV-LF-intro | ❌ | 1.00 | LF-03 | — | — |
| [GS-016](#gs-016) | medium | TW-03 ✓ | ✅ | 1.00 | TW-03, TW-08 | — | — |
| [GS-017](#gs-017) | medium | RLY-06 ✓ | ✅ | 0.50 | RLY-04, RLY-06 | RLY-04 | — |
| [GS-018](#gs-018) | medium | CS-01 ✓ | ✅ | 0.50 | MV-CS-intro, CS-01 | MV-CS-intro | — |
| [GS-019](#gs-019) | hard | CAR-04 ✓ | ✅ | 1.00 | CAR-04, CAR-06 | — | — |
| [GS-020](#gs-020) | hard | CSI-07 ✓ | ✅ | 1.00 | CSI-02, CSI-07 | — | — |

## Per question

Columns: **RRF** fused score · **Dense** rank (cosine) · **BM25** rank (score), `–` = BM25 score 0. Ranks are out of all chunks. ✗ rows = expected sections outside the top 5, at their real fused rank.

### GS-001

**easy** · expected: **NSI-01** · files: 01_network_supply_impedance.md

> What default voltage factors cmax and cmin does the impedance service use for the MV network supply impedance?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 |  | MV-NSI-intro | 0.0325 | 1 (0.721) | 2 (14.65) | 01_network_supply_impedance.md | MV Network Supply (Utility Source) Impedance |
| 2 |  | MV-SCC-intro | 0.0323 | 3 (0.645) | 1 (22.45) | 06_short_circuit_currents.md | MV Short-Circuit Currents and Peak Current |
| 3 | ✓ | **NSI-01** | 0.0320 | 2 (0.659) | 3 (14.23) | 01_network_supply_impedance.md | Source impedance magnitude (min and max) |
| 4 |  | MV-TRI-intro | 0.0301 | 5 (0.600) | 8 (8.20) | 02_transformer_impedance.md | MV/LV Transformer Impedance and Correction Factor KtMax |
| 5 |  | NSI-02 | 0.0297 | 4 (0.617) | 11 (7.75) | 01_network_supply_impedance.md | Source reactance from the R/X ratio |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 0 | 0.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-002

**easy** · expected: **NSI-04** · files: 01_network_supply_impedance.md

> How is the zero-sequence impedance of the utility network supply obtained, and does the same factor apply to MV cables?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **NSI-04** | 0.0328 | 1 (0.746) | 1 (19.51) | 01_network_supply_impedance.md | Source sequence impedances (Z1, Z2, Z0) |
| 2 |  | MV-NSI-intro | 0.0315 | 3 (0.691) | 4 (11.23) | 01_network_supply_impedance.md | MV Network Supply (Utility Source) Impedance |
| 3 |  | NSI-01 | 0.0306 | 4 (0.652) | 7 (9.81) | 01_network_supply_impedance.md | Source impedance magnitude (min and max) |
| 4 |  | FIA-02 | 0.0304 | 9 (0.595) | 3 (11.27) | 05_fault_impedance_assembly.md | Element impedance including the source and upstream cables |
| 5 |  | NSI-02 | 0.0299 | 8 (0.595) | 6 (9.91) | 01_network_supply_impedance.md | Source reactance from the R/X ratio |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-003

**easy** · expected: **TRI-01** · files: 02_transformer_impedance.md

> An 800 kVA MV/LV transformer has no TRShortCircuitRelativeVoltage given. What ukr does the impedance service use?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **TRI-01** | 0.0328 | 1 (0.662) | 1 (25.81) | 02_transformer_impedance.md | Short-circuit voltage ukr (user value or default table) |
| 2 |  | MV-TRI-intro | 0.0323 | 2 (0.629) | 2 (15.32) | 02_transformer_impedance.md | MV/LV Transformer Impedance and Correction Factor KtMax |
| 3 |  | TRI-02 | 0.0315 | 3 (0.619) | 4 (11.06) | 02_transformer_impedance.md | Transformer impedance, resistance and reactance |
| 4 |  | TRI-05 | 0.0299 | 4 (0.588) | 10 (7.14) | 02_transformer_impedance.md | Transformer sequence set |
| 5 |  | MV-SCC-intro | 0.0299 | 6 (0.573) | 8 (8.97) | 06_short_circuit_currents.md | MV Short-Circuit Currents and Peak Current |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-004

**easy** · expected: **CAR-02** · files: 03_cable_ac_resistance.md

> What temperature coefficients α20 does the code use to correct conductor DC resistance for copper and aluminium?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **CAR-02** | 0.0328 | 1 (0.672) | 1 (26.41) | 03_cable_ac_resistance.md | Temperature-corrected DC resistance R′ |
| 2 |  | CAR-01 | 0.0323 | 2 (0.627) | 2 (19.88) | 03_cable_ac_resistance.md | DC resistance at 20 °C (R20) |
| 3 |  | TW-02 | 0.0317 | 3 (0.617) | 3 (10.96) | 10_cable_thermal_withstand.md | Material constants K and β (IEC 60949 Table 1) |
| 4 |  | CAR-05 | 0.0310 | 5 (0.481) | 4 (8.89) | 03_cable_ac_resistance.md | Proximity-effect factor yp |
| 5 |  | MV-CAR-intro | 0.0292 | 11 (0.436) | 6 (7.07) | 03_cable_ac_resistance.md | MV Cable Conductor AC Resistance (IEC 60287-1-1) |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-005

**easy** · expected: **CAR-01** · files: 03_cable_ac_resistance.md

> What is the DC resistance at 20 °C of a 95 mm² aluminium conductor in the code's resistance table, and what unit does the code compute in?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **CAR-01** | 0.0328 | 1 (0.692) | 1 (25.40) | 03_cable_ac_resistance.md | DC resistance at 20 °C (R20) |
| 2 |  | CAR-02 | 0.0323 | 2 (0.653) | 2 (24.88) | 03_cable_ac_resistance.md | Temperature-corrected DC resistance R′ |
| 3 |  | TW-02 | 0.0317 | 3 (0.556) | 3 (19.42) | 10_cable_thermal_withstand.md | Material constants K and β (IEC 60949 Table 1) |
| 4 |  | CAR-05 | 0.0303 | 6 (0.465) | 6 (11.44) | 03_cable_ac_resistance.md | Proximity-effect factor yp |
| 5 |  | CAR-06 | 0.0301 | 5 (0.490) | 8 (11.19) | 03_cable_ac_resistance.md | Final AC conductor resistance R′L |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-006

**easy** · expected: **CAR-01** · files: 03_cable_ac_resistance.md

> What happens if the AC resistance calculation is run for a 10 mm² copper MV cable?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **CAR-01** | 0.0328 | 1 (0.696) | 1 (14.76) | 03_cable_ac_resistance.md | DC resistance at 20 °C (R20) |
| 2 |  | MV-CAR-intro | 0.0320 | 2 (0.679) | 3 (10.39) | 03_cable_ac_resistance.md | MV Cable Conductor AC Resistance (IEC 60287-1-1) |
| 3 |  | CAR-02 | 0.0320 | 3 (0.663) | 2 (11.15) | 03_cable_ac_resistance.md | Temperature-corrected DC resistance R′ |
| 4 |  | CAR-06 | 0.0308 | 4 (0.652) | 6 (9.11) | 03_cable_ac_resistance.md | Final AC conductor resistance R′L |
| 5 |  | TW-02 | 0.0308 | 6 (0.589) | 4 (10.26) | 10_cable_thermal_withstand.md | Material constants K and β (IEC 60949 Table 1) |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-007

**easy** · expected: **CSI-03** · files: 04_cable_sequence_impedance.md

> What electrical soil resistivity does the code use for soil type 'clay' when computing the earth penetration depth δ?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **CSI-03** | 0.0328 | 1 (0.616) | 1 (35.41) | 04_cable_sequence_impedance.md | Equivalent earth penetration depth δ |
| 2 |  | CS-02 | 0.0315 | 5 (0.379) | 2 (14.37) | 09_mv_cable_sizing_iec60502.md | Correction factors (IEC path) |
| 3 |  | CSI-09 | 0.0308 | 4 (0.383) | 6 (6.54) | 04_cable_sequence_impedance.md | Zero sequence with sheath earthed at both ends (Case 3, Eq. 16) |
| 4 |  | CS-06 | 0.0293 | 12 (0.337) | 5 (9.56) | 09_mv_cable_sizing_iec60502.md | Iterative convergence |
| 5 |  | FIA-04 | 0.0287 | 3 (0.389) | 18 (3.26) | 05_fault_impedance_assembly.md | Earth-fault denominator impedance (Ike2e, Ik2EL2, Ik2EL3) |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-008

**easy** · expected: **CS-01** · files: 09_mv_cable_sizing_iec60502.md

> What are the base installation conditions for IEC 60502-2 MV cable ratings (ambient temperatures, burial depth and soil thermal resistivity)?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **CS-01** | 0.0328 | 1 (0.740) | 1 (33.58) | 09_mv_cable_sizing_iec60502.md | IEC 60502-2 basis and scope (Confluence) |
| 2 |  | CS-02 | 0.0320 | 3 (0.617) | 2 (21.20) | 09_mv_cable_sizing_iec60502.md | Correction factors (IEC path) |
| 3 |  | CSI-03 | 0.0315 | 4 (0.590) | 3 (15.23) | 04_cable_sequence_impedance.md | Equivalent earth penetration depth δ |
| 4 |  | CS-07 | 0.0310 | 5 (0.579) | 4 (13.37) | 09_mv_cable_sizing_iec60502.md | MV cable sizing outputs |
| 5 |  | CS-06 | 0.0297 | 10 (0.547) | 5 (12.51) | 09_mv_cable_sizing_iec60502.md | Iterative convergence |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-009

**easy** · expected: **TW-02** · files: 10_cable_thermal_withstand.md

> What are the IEC 60949 material constants K and β for a copper conductor?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **TW-02** | 0.0328 | 1 (0.779) | 1 (24.93) | 10_cable_thermal_withstand.md | Material constants K and β (IEC 60949 Table 1) |
| 2 |  | TW-01 | 0.0323 | 2 (0.597) | 2 (14.88) | 10_cable_thermal_withstand.md | IEC 60949 adiabatic equation |
| 3 |  | CAR-02 | 0.0313 | 3 (0.589) | 5 (9.32) | 03_cable_ac_resistance.md | Temperature-corrected DC resistance R′ |
| 4 |  | CAR-01 | 0.0313 | 5 (0.576) | 3 (9.67) | 03_cable_ac_resistance.md | DC resistance at 20 °C (R20) |
| 5 |  | TW-04 | 0.0308 | 4 (0.589) | 6 (8.82) | 10_cable_thermal_withstand.md | Permissible thermal duty k2s2 (code) |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-010

**easy** · expected: **TW-03** · files: 10_cable_thermal_withstand.md

> Which initial and final conductor temperatures are used for an XLPE-insulated cable in the thermal withstand check?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **TW-03** | 0.0328 | 1 (0.710) | 1 (20.20) | 10_cable_thermal_withstand.md | Temperature selection (θf and θi) |
| 2 |  | TW-08 | 0.0320 | 2 (0.614) | 3 (9.28) | 10_cable_thermal_withstand.md | Worked examples (Confluence) |
| 3 |  | TW-04 | 0.0318 | 4 (0.567) | 2 (10.12) | 10_cable_thermal_withstand.md | Permissible thermal duty k2s2 (code) |
| 4 |  | MV-TW-intro | 0.0303 | 5 (0.559) | 7 (7.92) | 10_cable_thermal_withstand.md | MV Cable Short-Circuit Thermal Withstand (IEC 60949) |
| 5 |  | TW-01 | 0.0301 | 7 (0.526) | 6 (8.23) | 10_cable_thermal_withstand.md | IEC 60949 adiabatic equation |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-011

**easy** · expected: **RLY-01** · files: 11_relay_clearing_time_and_coordination.md

> What are the IEC IDMT coefficients A and P for the Very Inverse (VI) curve, and what is the trip-time formula?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **RLY-01** | 0.0328 | 1 (0.747) | 1 (42.31) | 11_relay_clearing_time_and_coordination.md | IEC IDMT inverse-time trip time |
| 2 |  | RLY-06 | 0.0320 | 2 (0.477) | 3 (9.37) | 11_relay_clearing_time_and_coordination.md | Worked example (computed from RLY-01…RLY-04) |
| 3 |  | RLY-02 | 0.0318 | 4 (0.460) | 2 (10.08) | 11_relay_clearing_time_and_coordination.md | High-set stage and relay trip selection |
| 4 |  | MV-RLY-intro | 0.0310 | 5 (0.459) | 4 (9.27) | 11_relay_clearing_time_and_coordination.md | Relay IDMT Trip Time, Fault Clearing Time, Cable Thermal Stress and Coordination (Manual mode) |
| 5 |  | RLY-03 | 0.0303 | 7 (0.449) | 5 (9.21) | 11_relay_clearing_time_and_coordination.md | Relay accuracy allowance and complete clearing time |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-012

**easy** · expected: **RLY-03** · files: 11_relay_clearing_time_and_coordination.md

> What values are used for the circuit-breaker breaking time C and the trip-path delay D in the complete fault clearing time?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **RLY-03** | 0.0328 | 1 (0.668) | 1 (34.52) | 11_relay_clearing_time_and_coordination.md | Relay accuracy allowance and complete clearing time |
| 2 |  | MV-RLY-intro | 0.0323 | 2 (0.602) | 2 (16.12) | 11_relay_clearing_time_and_coordination.md | Relay IDMT Trip Time, Fault Clearing Time, Cable Thermal Stress and Coordination (Manual mode) |
| 3 |  | RLY-02 | 0.0315 | 4 (0.573) | 3 (15.21) | 11_relay_clearing_time_and_coordination.md | High-set stage and relay trip selection |
| 4 |  | RLY-01 | 0.0313 | 3 (0.593) | 5 (13.64) | 11_relay_clearing_time_and_coordination.md | IEC IDMT inverse-time trip time |
| 5 |  | RLY-05 | 0.0310 | 5 (0.547) | 4 (15.12) | 11_relay_clearing_time_and_coordination.md | Primary/backup coordination gap |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-013

**easy** · expected: **PD-01** · files: 12_protection_device_parameters.md

> Can the breaker service compute protection-device parameters for a system with a line-to-line voltage of 690 V?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **PD-01** | 0.0328 | 1 (0.665) | 1 (28.56) | 12_protection_device_parameters.md | Voltage validation |
| 2 |  | MV-PD-intro | 0.0320 | 2 (0.597) | 3 (13.39) | 12_protection_device_parameters.md | MV Protection Device Parameters (Circuit Breaker, Fuse, Switch) and Isd/Tsd Coordination |
| 3 |  | PD-04 | 0.0315 | 3 (0.543) | 4 (11.60) | 12_protection_device_parameters.md | Short-time withstand, making capacity and SC protection rating |
| 4 |  | PD-05 | 0.0311 | 7 (0.446) | 2 (13.43) | 12_protection_device_parameters.md | Isd / Tsd setting coordination across network levels |
| 5 |  | PD-03 | 0.0308 | 5 (0.512) | 5 (11.49) | 12_protection_device_parameters.md | Minimum rated current (over-rating factor) |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-014

**easy** · expected: **TRI-01** · files: 02_transformer_impedance.md

> What happens if a 4000 kVA transformer is modelled without a user-supplied short-circuit voltage?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **TRI-01** | 0.0328 | 1 (0.546) | 1 (12.89) | 02_transformer_impedance.md | Short-circuit voltage ukr (user value or default table) |
| 2 |  | MV-TRI-intro | 0.0315 | 2 (0.537) | 5 (6.20) | 02_transformer_impedance.md | MV/LV Transformer Impedance and Correction Factor KtMax |
| 3 |  | MV-LF-intro | 0.0304 | 10 (0.439) | 2 (8.07) | 08_mv_load_flow.md | MV Load Flow (Power and Current) |
| 4 |  | TRI-02 | 0.0301 | 6 (0.467) | 7 (5.80) | 02_transformer_impedance.md | Transformer impedance, resistance and reactance |
| 5 |  | MV-SCC-intro | 0.0299 | 5 (0.474) | 9 (5.01) | 06_short_circuit_currents.md | MV Short-Circuit Currents and Peak Current |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-015

**medium** · expected: **LF-03** · files: 08_mv_load_flow.md

> An MV/LV transformer rated 1,000,000 VA with a design power factor of 0.8 is on an 11 kV network with no upstream voltage drop. What S, P, Q and line current does the load-flow service report, and how does the current change if there is an upstream voltage drop?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 |  | MV-LF-intro | 0.0325 | 1 (0.707) | 2 (45.12) | 08_mv_load_flow.md | MV Load Flow (Power and Current) |
| 2 | ✓ | **LF-03** | 0.0325 | 2 (0.706) | 1 (52.03) | 08_mv_load_flow.md | Transformer line current |
| 3 |  | LF-02 | 0.0315 | 3 (0.681) | 4 (30.62) | 08_mv_load_flow.md | Transformer apparent, active and reactive power |
| 4 |  | LF-01 | 0.0315 | 4 (0.632) | 3 (33.36) | 08_mv_load_flow.md | Network voltage with upstream voltage drop |
| 5 |  | LF-04 | 0.0308 | 5 (0.627) | 5 (26.50) | 08_mv_load_flow.md | Upstream aggregation (busbars, cables, network supply) |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 0 | 0.00 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-016

**medium** · expected: **TW-03, TW-08** · files: 10_cable_thermal_withstand.md

> During thermal-withstand resizing, a PVC-insulated copper cable moves from 300 mm² to 400 mm². What happens to the final temperature θf, and which θf applies to a 2 × 185 mm² parallel run?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **TW-03** | 0.0328 | 1 (0.698) | 1 (42.16) | 10_cable_thermal_withstand.md | Temperature selection (θf and θi) |
| 2 | ✓ | **TW-08** | 0.0323 | 2 (0.610) | 2 (31.83) | 10_cable_thermal_withstand.md | Worked examples (Confluence) |
| 3 |  | TW-07 | 0.0317 | 3 (0.607) | 3 (24.70) | 10_cable_thermal_withstand.md | Required CSA for breaking-capacity duty (resize formula) |
| 4 |  | TW-01 | 0.0308 | 5 (0.543) | 5 (23.36) | 10_cable_thermal_withstand.md | IEC 60949 adiabatic equation |
| 5 |  | TW-04 | 0.0301 | 4 (0.593) | 9 (13.10) | 10_cable_thermal_withstand.md | Permissible thermal duty k2s2 (code) |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 0.50 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-017

**medium** · expected: **RLY-04, RLY-06** · files: 11_relay_clearing_time_and_coordination.md

> A phase-stage relay uses the Normal Inverse curve with TMS = 0.1 and a pickup of 1,000 A, and it sees a fault current of 10,000 A. What are the relay trip time, accuracy allowance B, complete clearing time and let-through energy Wcalc, and does a Cu 185 mm² PVC 70/160 °C cable pass?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **RLY-06** | 0.0328 | 1 (0.716) | 1 (64.45) | 11_relay_clearing_time_and_coordination.md | Worked example (computed from RLY-01…RLY-04) |
| 2 |  | TW-08 | 0.0320 | 3 (0.660) | 2 (49.08) | 10_cable_thermal_withstand.md | Worked examples (Confluence) |
| 3 |  | RLY-02 | 0.0315 | 2 (0.677) | 5 (36.29) | 11_relay_clearing_time_and_coordination.md | High-set stage and relay trip selection |
| 4 |  | RLY-03 | 0.0313 | 5 (0.643) | 3 (47.94) | 11_relay_clearing_time_and_coordination.md | Relay accuracy allowance and complete clearing time |
| 5 |  | RLY-01 | 0.0312 | 4 (0.658) | 4 (47.03) | 11_relay_clearing_time_and_coordination.md | IEC IDMT inverse-time trip time |
| 6 | ✗ | **RLY-04** *(missed)* | 0.0303 | 6 (0.616) | 6 (34.29) | 11_relay_clearing_time_and_coordination.md | Cable thermal stress check (Wcalc vs Wlim) |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 0.50 | 1 | 0.50 | 1 | 0.50 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-018

**medium** · expected: **MV-CS-intro, CS-01** · files: 09_mv_cable_sizing_iec60502.md

> What is the tabulated current rating in amperes of a 240 mm² copper XLPE MV cable buried directly in ground under IEC 60502-2?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **CS-01** | 0.0328 | 1 (0.662) | 1 (14.96) | 09_mv_cable_sizing_iec60502.md | IEC 60502-2 basis and scope (Confluence) |
| 2 |  | TW-08 | 0.0323 | 2 (0.618) | 2 (14.83) | 10_cable_thermal_withstand.md | Worked examples (Confluence) |
| 3 |  | CS-04 | 0.0315 | 3 (0.612) | 4 (11.93) | 09_mv_cable_sizing_iec60502.md | Required current per cable Iz′ (Izth) |
| 4 |  | CS-02 | 0.0310 | 4 (0.597) | 5 (11.51) | 09_mv_cable_sizing_iec60502.md | Correction factors (IEC path) |
| 5 |  | CS-07 | 0.0299 | 5 (0.596) | 9 (7.14) | 09_mv_cable_sizing_iec60502.md | MV cable sizing outputs |
| 6 | ✗ | **MV-CS-intro** *(missed)* | 0.0299 | 6 (0.590) | 8 (8.13) | 09_mv_cable_sizing_iec60502.md | MV Cable Sizing / Current-Carrying Capacity (IEC 60502-2 and NFC) |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 0.50 | 1 | 0.50 | 1 | 0.50 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-019

**hard** · expected: **CAR-04, CAR-06** · files: 03_cable_ac_resistance.md

> For a multi-core MV cable with asymmetrical conductor spacing (d23 > 0 and d23 ≠ d12), which axis spacing s does the code use for the proximity effect, and how is the final AC conductor resistance R′L obtained from R′, ys and yp?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **CAR-04** | 0.0328 | 1 (0.752) | 1 (69.17) | 03_cable_ac_resistance.md | Proximity-effect axis spacing s |
| 2 | ✓ | **CAR-06** | 0.0318 | 2 (0.676) | 4 (31.37) | 03_cable_ac_resistance.md | Final AC conductor resistance R′L |
| 3 |  | CSI-02 | 0.0318 | 4 (0.654) | 2 (45.07) | 04_cable_sequence_impedance.md | Equivalent geometric mean distance d (GMD) |
| 4 |  | MV-CAR-intro | 0.0317 | 3 (0.667) | 3 (36.62) | 03_cable_ac_resistance.md | MV Cable Conductor AC Resistance (IEC 60287-1-1) |
| 5 |  | CAR-05 | 0.0308 | 5 (0.652) | 5 (29.26) | 03_cable_ac_resistance.md | Proximity-effect factor yp |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 0.50 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

### GS-020

**hard** · expected: **CSI-02, CSI-07** · files: 04_cable_sequence_impedance.md

> A three-core (multi-core) MV cable has its metallic sheath present, earthed at both ends with bonding 'BothEnds', and valid sheath radii and resistance. Does the code apply the sheath-earthed-at-both-ends (Case 3) sequence impedance equations? Which equations are used, and what spacing d applies?

| # | | Section | RRF | Dense | BM25 | File | Title |
|---:|:---:|---|---:|---:|---:|---|---|
| 1 | ✓ | **CSI-07** | 0.0328 | 1 (0.652) | 1 (52.01) | 04_cable_sequence_impedance.md | Sheath/screen and armour branch decision |
| 2 | ✓ | **CSI-02** | 0.0317 | 3 (0.616) | 3 (33.45) | 04_cable_sequence_impedance.md | Equivalent geometric mean distance d (GMD) |
| 3 |  | CSI-08 | 0.0315 | 5 (0.589) | 2 (36.10) | 04_cable_sequence_impedance.md | Positive sequence with sheath earthed at both ends (Case 3, Eq. 15) |
| 4 |  | MV-CSI-intro | 0.0308 | 2 (0.632) | 8 (24.35) | 04_cable_sequence_impedance.md | MV Cable Sequence Impedance (IEC TR 60909-2 Table 7, IEC 60909-3) |
| 5 |  | CSI-04 | 0.0308 | 4 (0.600) | 6 (26.68) | 04_cable_sequence_impedance.md | Base positive-sequence impedance Z′1 (IEC TR 60909-2 Eq. 10) |

| | Hit@1 | Recall@1 | Hit@3 | Recall@3 | Hit@5 | Recall@5 |
|---|---:|---:|---:|---:|---:|---:|
| Section | 1 | 0.50 | 1 | 1.00 | 1 | 1.00 |
| File | 1 | 1.00 | 1 | 1.00 | 1 | 1.00 |

