---
doc_id: MV-FIA
title: Fault-Loop Impedance Assembly for MV Short-Circuit Calculation
calculation: Combining source, transformer and cable sequence impedances into the fault impedances (Zik3, Zik2, Zik1, Zike2e, Zik2el2, Zik2el3) consumed by the short-circuit service
microservice: antar-ms-impedance-service
standards_cited_in_sources: [IEC 60909-0]
---

# Fault-Loop Impedance Assembly for MV Short-Circuit Calculation

Calculation: the impedance service turns sequence impedances (Z1, Z2, Z0) into the fault impedances that the short-circuit service needs. Confluence: *"assemble source + transformer + cable + other sequence impedances to the fault location and carry out the IEC 60909-0 short-circuit calculation."*

Every quantity has a **Max** set and a **Min** set. The **Min impedance** set gives the **maximum fault current**, and the **Max impedance** set gives the **minimum fault current**.

## FIA-01 · Parallel-source adjustment for cables fed by a transformer

Calculation: an extra impedance term for cables whose upstream transformer has sources in parallel.

```
If HasSourceInParallel and NumberOfSourcesInParallel = n > 1:
    divisor = n − 1   if the cable is connected directly to that transformer (ConnectedSourceEntityId = transformer EntityId)
    divisor = n       otherwise
    (R_par, X_par) = (Rt + R_cable_section, Xt + X_cable_section) / divisor
Else: no parallel term.
```

Cable totals:
- `RMax = RPhTotal + R_par`, `RMin = R1phTotal + R_par(min)`
- `XMax = XMin = XPhTotal + X_par`
- `R0/X0 totals = zero-sequence section totals + R_par/X_par` (zero-sequence parallel terms)

## FIA-02 · Element impedance including the source and upstream cables

Calculation: the with-source sequence impedances for one network element (cable or transformer).

```
R1,max = R1,element,max + Rq,max + Σ R1,max(cables)      X1,max = X1,element,max + Xq,max + Σ X1,max(cables)
R1,min = R1,element,min + Rq,min + Σ R1,min(cables)      X1,min = X1,element,min + Xq,min + Σ X1,min(cables)
R2, X2: same pattern as R1, X1 (Z2 = Z1)
R0,max = R0,element,max + R0q,max + Σ R0,max(cables)     (same for X0 and the min set)
```

- Rq, Xq, R0q and X0q come from MV-NSI.
- In code, `Σ(cables)` is the sum of the sequence values of all cable results **already computed** in the response, not only the upstream chain.
- A transformer's element values come from MV-TRI. A cable's element values come from MV-CSI plus FIA-01.
- The network-supply result itself is reported without any added source or cable terms.

## FIA-03 · Fault impedances for three-phase, two-phase and single-phase faults

Calculation: R, X and Z for the Ik3, Ik2 and Ik1 fault types (separately for the max and min sets).

```
Rik3 = R1                Xik3 = X1                Zik3 = |Z1|
Rik2 = R1 + R2           Xik2 = X1 + X2           Zik2 = |Z1| + |Z2|
Rik1 = R1 + R2 + R0      Xik1 = X1 + X2 + X0      Zik1 = |Z1| + |Z2| + |Z0|
```

- |Z| = √(R² + X²). In code Zik2 and Zik1 are **sums of magnitudes**, not the magnitude of the summed complex values.

## FIA-04 · Earth-fault denominator impedance (Ike2e, Ik2EL2, Ik2EL3)

Calculation: the complex denominator used by the double-earth-fault and two-phase-to-earth currents.

```
Z_E = Z1·Z2 + Z2·Z0 + Z1·Z0              (complex products and sum)
Rike2e = Rik2el2 = Rik2el3 = Re(Z_E)
Xike2e = Xik2el2 = Xik2el3 = Im(Z_E)
Zike2e = Zik2el2 = Zik2el3 = |Z_E|
```

## FIA-05 · Recovering Z0 and Z2 in the short-circuit service

Calculation: how the short-circuit service extracts the sequence parts from the impedance data it receives.

```
R0 = Rik1 − Rik2,   X0 = Xik1 − Xik2
R2 = Rik2 − Rik3,   X2 = Xik2 − Xik3
```

These are computed per set (Max and Min) and used in SCC-04 … SCC-06.
