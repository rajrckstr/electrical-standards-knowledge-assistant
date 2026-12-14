---
doc_id: MV-TRI
title: MV/LV Transformer Impedance and Correction Factor KtMax
calculation: Transformer short-circuit impedance, resistance, reactance, zero-sequence resistance and KtMax
microservice: antar-ms-impedance-service
standards_cited_in_sources: []
---

# MV/LV Transformer Impedance and Correction Factor KtMax

Calculation: the impedance service models each MV/LV transformer from its rated power, its secondary nominal voltage, its short-circuit voltage ukr and its total (load) losses.

## TRI-01 · Short-circuit voltage ukr (user value or default table)

Calculation: the transformer relative short-circuit voltage ukr, used as a fraction.

- If `TRShortCircuitRelativeVoltage` is provided and is not 0, then `ukr = TRShortCircuitRelativeVoltage / 100` (a percentage converted to a fraction).
- Otherwise ukr comes from the rated power (rated VA ÷ 1000 → kVA), using this table (`CalculationHelper.TransformerPowerRanges`, both ends inclusive):

- Rated power (kVA): **0 – 630** — ukr (fraction): 0.04
- Rated power (kVA): **631 – 800** — ukr (fraction): 0.045
- Rated power (kVA): **801 – 1250** — ukr (fraction): 0.05
- Rated power (kVA): **1251 – 1600** — ukr (fraction): 0.06
- Rated power (kVA): **1601 – 2000** — ukr (fraction): 0.07
- Rated power (kVA): **2001 – 3500** — ukr (fraction): 0.07

- Power above **3500 kVA** (`MaxTransformerPowerKva`) throws `ArgumentOutOfRangeException` ("exceeds the maximum supported rating"). A power that falls in no range also throws.

## TRI-02 · Transformer impedance, resistance and reactance

Calculation: transformer positive-sequence impedance Zt, resistance Rt and reactance Xt.

```
Zt = ukr × Urt² / Srt
Rt = Pkr × Urt² / Srt²
Xt = √(Zt² − Rt²)
```

- Symbol: **Urt** — Code field: `SecondaryNominalVoltage`; Meaning: Transformer voltage used in the impedance formula (the secondary nominal voltage in code)
- Symbol: **Srt** — Code field: `RatedApparentPower`; Meaning: Rated apparent power (VA)
- Symbol: **Pkr** — Code field: `TRTotalLoss`; Meaning: Transformer total loss
- Symbol: **ukr** — Code field: see TRI-01; Meaning: Short-circuit voltage as a fraction

## TRI-03 · Impedance correction factor KtMax (and KtMin)

Calculation: the transformer correction factor reported with the transformer impedance result.

```
xt     = Xt / (Urt² / Srt)                 (relative reactance)
KtMax  = 0.95 × cmax / (1 + 0.6 × xt)      (0 if the denominator ≤ 0)
KtMin  = 1
```

- `cmax` = `DefaultValues.MvCmax` = **1.10** (antar-business-layer), so `KtMax = 0.95 × 1.10 / (1 + 0.6 × xt) = 1.045 / (1 + 0.6 × xt)`.

## TRI-04 · Transformer zero-sequence resistance (secondary grounding)

Calculation: transformer zero-sequence resistance R0.

```
R0 = Rt                                     (default: R0 = R1)
R0 = Rt + 3 × R_ground    if TRSecondaryGroundingResistance > 0
```

- Only **Delta–Star** or **Star–Star** connections (from `TransformerPrimaryConnection` / `TransformerSecondaryConnection`) are accepted. Any other connection throws `InvalidOperationException`: *"Transformer zero-sequence impedance calculation requires a Delta-Star or Star-Star connection with a positive secondary grounding resistance."*

## TRI-05 · Transformer sequence set

Calculation: transformer positive-, negative- and zero-sequence values before the source and cables are added.

```
R1 = R2 = Rt,   X1 = X2 = Xt         (max = min)
R0 = value from TRI-04,   X0 = Xt
```

These values are then combined with the network-supply impedance and the summed cable impedances to form the transformer fault-loop impedances (see MV-FIA).
