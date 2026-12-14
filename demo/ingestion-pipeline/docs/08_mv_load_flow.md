---
doc_id: MV-LF
title: MV Load Flow (Power and Current)
calculation: Transformer apparent/active/reactive power and line current, upstream aggregation, worst case across operating modes
microservice: antar-ms-load-flow-calculation
standards_cited_in_sources: []
---

# MV Load Flow (Power and Current)

Calculation: MV load flow, computed from the MV/LV transformers (leaf loads) and aggregated upstream through busbars, cables and the network supply. README: *"Transformer rated VA is converted to kVA; line current uses apparent power divided by √3 times line-to-line voltage. After voltage drop the transformer power stays fixed while current changes."*

## LF-01 · Network voltage with upstream voltage drop

Calculation: the voltage used for current calculation when load flow runs with voltage drop.

```
U_net = LineToLineVoltage − UpStreamTotalVoltageDrop     if UpStreamTotalVoltageDrop > 0
U_net = LineToLineVoltage                                 otherwise
```

## LF-02 · Transformer apparent, active and reactive power

Calculation: power demand of each MV/LV transformer (entity type `MvLvTransformerSource` = "mv-lv-transformer-source").

```
S (kVA)   = RatedApparentPower (VA) / 1000         (0 if not > 0)
P (kW)    = S × cos φ
Q (kVAr)  = S × √(1 − cos²φ)
```

- cos φ = `DesignPowerFactor`.
- P and Q are rounded to 2 decimals.

## LF-03 · Transformer line current

Calculation: MV line current drawn by each transformer.

```
I (A) = S (kVA) × 1000 / (√3 × U_net)
I_L1 = I_L2 = I_L3 = I
```

- Rounded to 2 decimals. Because S is fixed, a lower U_net (after voltage drop) gives a higher current.

Worked example (computed from LF-02/LF-03): S = 1,000,000 VA, cos φ = 0.8 and U = 11,000 V with no upstream drop give S = 1000 kVA, P = 800 kW, Q = 600 kVAr and I = 52.49 A.

Helper also present (not used in the main flow): `S (kVA) = U × I / 1000`.

## LF-04 · Upstream aggregation (busbars, cables, network supply)

Calculation: power and current of every non-transformer device.

```
S_parent = Σ S_children      P_parent = Σ P_children      Q_parent = Σ Q_children
I_parent = Σ I_children (Line1, same value for Line2/Line3)
NetworkVoltage_parent = device LineToLineVoltage
```

- Processed bottom-up level by level (BFS), starting from the direct parents of the transformers. Each device is aggregated only after all its children.

## LF-05 · Worst case across operating modes and cable power reset

Calculation: the final value reported for an entity that appears in several operating modes.

```
S = max(S over modes),  P = max(P),  Q = max(Q)
I_Lk = max(I_Lk over modes)   for k = 1, 2, 3
```

- After this step, cable entities (`PowerConnection` = "powerconnection") have S, P and Q **set to 0** in every mode response. Their currents are kept.
- README: *"These quantities are not a full electrical-conformity verdict."*
