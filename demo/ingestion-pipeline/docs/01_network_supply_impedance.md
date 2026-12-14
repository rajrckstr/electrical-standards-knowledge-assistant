---
doc_id: MV-NSI
title: MV Network Supply (Utility Source) Impedance
calculation: Network supply positive/negative/zero-sequence impedance used for short-circuit studies
microservice: antar-ms-impedance-service
standards_cited_in_sources: []
---

# MV Network Supply (Utility Source) Impedance

Calculation: the MV network supply (utility grid) equivalent impedance, from the network short-circuit power and the R/X ratio. The impedance service computes it first. Every downstream cable and transformer result adds it as the source contribution.

Design rule stated in code (feature 4109/4110): **minimum impedance gives the maximum fault current, and maximum impedance gives the minimum fault current.** So the minimum impedance uses the maximum short-circuit power and `cmax`, and the maximum impedance uses the minimum short-circuit power and `cmin`.

## NSI-01 · Source impedance magnitude (min and max)

Calculation: MV network supply impedance magnitude Zq.

```
Zq,min = cmax × Un² / Sk,max
Zq,max = cmin × Un² / Sk,min
```

- Symbol: **Un** — Code field: `NetworkSupply.Properties.NetworkVoltage`; Meaning: Network (no-load) line-to-line voltage
- Symbol: **Sk,max** — Code field: `NS_SCPowerMax`; Meaning: Maximum network short-circuit power
- Symbol: **Sk,min** — Code field: `NS_SCPowerMin`; Meaning: Minimum network short-circuit power
- Symbol: **cmax** — Code field: `DefaultValues.MvCmax`; Meaning: Voltage factor for maximum fault current = **1.10** (antar-business-layer `DefaultValues`)
- Symbol: **cmin** — Code field: `DefaultValues.MvCmin`; Meaning: Voltage factor for minimum fault current = **1.0** (antar-business-layer `DefaultValues`)

With these values: `Zq,min = 1.10 × Un² / Sk,max` and `Zq,max = 1.0 × Un² / Sk,min`.

## NSI-02 · Source reactance from the R/X ratio

Calculation: MV network supply reactance Xq, split from Zq using the R/X ratio.

```
Xq,max = Zq,max / √(1 + (R/X)min²)
Xq,min = Zq,min / √(1 + (R/X)max²)
```

- `(R/X)max` = `NS_RXratioSCCmax`, which is paired with the minimum impedance (maximum fault).
- `(R/X)min` = `NS_RXratioSCCmin`, which is paired with the maximum impedance (minimum fault).

## NSI-03 · Source resistance from the R/X ratio

Calculation: MV network supply resistance Rq.

```
Rq,max = (R/X)min × Xq,max
Rq,min = (R/X)max × Xq,min
```

## NSI-04 · Source sequence impedances (Z1, Z2, Z0)

Calculation: positive-, negative- and zero-sequence impedances of the MV network supply.

```
Positive sequence:  R1 = Rq,   X1 = Xq            (max and min sets)
Negative sequence:  R2 = R1,   X2 = X1            (Z2 = Z1)
Zero sequence:      R0q = 3 × Rq,   X0q = 3 × Xq   (max and min sets)
```

- The factor 3 is `ImpedanceConstants.NetworkSupplyZeroSequenceFactor = 3`. The code comment calls it a *"project assumption Z0 = 3 × Z1 when utility Z0 is unavailable"*.
- The network supply result is reported on its own, with no cable or transformer contribution added. The same Rq/Xq and R0q/X0q values are then added as the source part of every downstream cable and transformer fault impedance (see MV-FIA).

**Implementation note.** The Confluence sequence-impedance guide says Z0 *for cables* must follow the actual return path and must not be an arbitrary multiple of Z1. The ×3 factor above applies only to the **utility source**, and only as a stated project assumption.
