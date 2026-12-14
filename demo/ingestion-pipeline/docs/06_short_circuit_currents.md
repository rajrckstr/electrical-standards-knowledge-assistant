---
doc_id: MV-SCC
title: MV Short-Circuit Currents and Peak Current
calculation: Three-phase, two-phase, single-phase, double-earth and two-phase-to-earth short-circuit currents (max/min) and peak currents for network supply, MV/LV transformers and cables
microservice: antar-ms-short-circuit-current-calculation
standards_cited_in_sources: [IEC 60909-0]
---

# MV Short-Circuit Currents and Peak Current

Calculation: the short-circuit service takes the impedance data from the impedance service (MV-FIA) and computes fault currents for the **network supply**, each **MV/LV transformer** and each **cable**.

- Voltage U is `LineToLineVoltage` for the network supply and cables, and `InLineToLineVoltage` for transformers.
- The voltage factors `CMax` and `CMin` come from the request (`MvShortCircuitCurrentRequest`). Their numeric values are not fixed in the service code.
- Rule (feature 4109/4110): **Max current = CMax with the Min impedance. Min current = CMin with the Max impedance.**

## SCC-01 · Three-phase short-circuit current Ik3

Calculation: symmetrical three-phase fault current.

```
Ik3 = c × U / (√3 × Zik3)
Ik3max = CMax × U / (√3 × Zik3Min)
Ik3min = CMin × U / (√3 × Zik3Max)
```

## SCC-02 · Two-phase short-circuit current Ik2

Calculation: line-to-line (two-phase, no earth) fault current.

```
Ik2 = c × U / Zik2
Ik2max = CMax × U / Zik2Min
Ik2min = CMin × U / Zik2Max
```

## SCC-03 · Single-phase (line-to-earth) short-circuit current Ik1

Calculation: single line-to-earth fault current.

```
Ik1 = √3 × c × U / Zik1
Ik1max = CMax × U × √3 / Zik1Min
Ik1min = CMin × U × √3 / Zik1Max
```

## SCC-04 · Double earth-fault current Ike2e

Calculation: earth current for a two-phase-to-earth fault (code name `Ike2e`).

```
Z2 = (Rik2 − Rik3) + j (Xik2 − Xik3)
Ike2e = √3 × c × U × |Z2| / Zike2e
Ike2e,max = √3 × CMax × U × |Z2,min| / Zike2e,Min
Ike2e,min = √3 × CMin × U × |Z2,max| / Zike2e,Max
```

- Zike2e = |Z1Z2 + Z2Z0 + Z1Z0| (MV-FIA FIA-04).
- The result is 0 if |Z2| ≤ 0.

## SCC-05 · Two-phase-to-earth line currents Ik2EL2 and Ik2EL3

Calculation: line currents in phases L2 and L3 for a two-phase-to-earth fault, using the operator a.

```
a  = −0.5 + j √3/2         a² = −0.5 − j √3/2
Z0 = (Rik1 − Rik2) + j (Xik1 − Xik2)

Ik2EL2 = c × U × |Z0 − a·Z2|  / Zik2el2
Ik2EL3 = c × U × |Z0 − a²·Z2| / Zik2el3
```

- Max values use CMax with the Min impedance set, and min values use CMin with the Max impedance set.
- The result is 0 if the numerator magnitude ≤ 0.

## SCC-06 · Peak short-circuit current ip

Calculation: peak current from the symmetrical fault current and the network R/X ratio.

```
k  = 1.02 + 0.98 × e^(−3 × R/X)
ip = k × √2 × Ik
```

- Applied to every fault type (Ik3, Ik2, Ik1, Ike2e, Ik2EL2, Ik2EL3).
- **Max** peak values use `NS_RXratioSCCmax`, and **min** peak values use `NS_RXratioSCCmin`.
- Code uses the network-supply R/X ratios for the network supply, the transformer **and** the cable results.

## SCC-07 · Outputs per entity

Calculation: what is returned for each entity (network supply, MV/LV transformer, cable).

- `FaultCurrent`: Ik3Max/Min, Ik2Max/Min, Ik1Max/Min, Ike2emax/min, Ik2el2max/min, Ik2el3max/min.
- `PeakCurrent`: the same set, each passed through SCC-06.
- These values feed protection-device rating (MV-PD: `UpIk3Max`, `UpIk2Max`, `UpIk1Max`, `UpIk3MaxPeakCurrent`, `UpIKE2Emin`) and thermal-withstand checks (MV-TW / MV-RLY, through breaker network parameters "IK3Max", "IK2Min", "IK2EL2Max" and "IK2EL3Max", defined in antar-business-layer `Constants`).
