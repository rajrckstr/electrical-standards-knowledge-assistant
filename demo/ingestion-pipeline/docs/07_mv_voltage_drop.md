---
doc_id: MV-VD
title: MV Cable Voltage Drop
calculation: MV cable segment voltage drop, relative voltage drop, maximum cable length and cumulative voltage drop per operating mode
microservice: antar-ms-voltage-drop
standards_cited_in_sources: [IEEE 141, IEC 60364-5-52, IEC 60502-2, IEC 60287]
---

# MV Cable Voltage Drop

Calculation: voltage drop along each MV cable. The Confluence page *MV Cable voltage drop* states: **"MV cable voltage drop to be calculated using IEEE 141 standard."** The MV Cable sizing IEC page lists IEC 60364-5-52 as the voltage-drop method/limits reference, IEC 60502-2 for cable electrical parameters (R, X), and IEC 60287 for detailed R/X derivation.

The README says the service calculates **segment drop, relative drop, maximum length and per-mode cumulative drop**. These are distinct quantities: *the MV orchestrator's re-sizing conditions use each cable's relative drop, not the cumulative drop.*

## VD-01 · Cable resistance and reactance for voltage drop

Calculation: cable R and X used by the MV voltage-drop formula.

```
S = CableCrossSectionArea × NumberOfCables
R = ρθ × L / S
X = λ × L / NumberOfCables
cos φ = DesignPowerFactor,   sin φ = √(1 − cos²φ)
```

- Symbol: **ρθ** — Code field: `RhoTheta`; Meaning: Conductor resistivity at operating temperature (supplied by caller)
- Symbol: **λ** — Code field: `Lamda`; Meaning: Cable reactance per unit length (supplied by caller)
- Symbol: **L** — Code field: `CableLength`; Meaning: Cable length (integer)
- Symbol: **Ib** — Code field: `DesignCurrentForVD`; Meaning: Design current for voltage drop
- Symbol: **N** — Code field: `NumberOfCables`; Meaning: Parallel cables per phase

- The MV service applies **no unit conversions**, so all inputs must use consistent units.

## VD-02 · MV segment voltage drop Δu

Calculation: absolute voltage drop of one MV cable segment.

```
es = U / √3                  (U = LineToLineVoltage)

Δu = ( es + Ib·R·cos φ + Ib·X·sin φ ) − √( es² − ( Ib·X·cos φ − Ib·R·sin φ )² )
```

- This is the exact expression the MV service implements. It is **not** a simplified `b × (R cos φ + X sin φ) × Ib` form.
- `BConstant` is **not** used in Δu. It appears only in the maximum-length formula (VD-04).

## VD-03 · MV relative voltage drop Δu%

Calculation: relative voltage drop of one MV cable segment.

```
Δu_rel (%) = 100 × Δu / (U / √3)
```

## VD-04 · Maximum cable length for the allowed voltage drop

Calculation: the longest cable that stays within the allowed relative drop.

```
ΔuMax   = MaxAllowableRelativeVoltageDrop × (U / √3)
R′      = ρθ / S                    (S = CSA × N)
X′      = λ / N
L_max   = ΔuMax / ( Ib × b × ( R′ cos φ + X′ sin φ ) )
```

- b = `BConstant`, supplied by the caller. The service tests use b = 1 for the three-phase case and b = 2 for the single-phase case.
- **Implementation note.** Code multiplies `MaxAllowableRelativeVoltageDrop` directly by the phase voltage (no ÷ 100).

## VD-05 · Cumulative (total) voltage drop along the network

Calculation: total voltage drop from the source to each cable, per operating mode.

```
Root cable (no ConnectedSourceEntityId):  TotalΔu = Δu,          TotalΔu% = Δu%
Child cable:                              TotalΔu = Δu + TotalΔu(parent),   TotalΔu% = Δu% + TotalΔu%(parent)
```

- The tree is built from `ConnectedSourceEntityId`. Depth levels are assigned breadth-first (BFS) from the roots, and the levels are processed in order so parents are always computed before children.
- Requests are grouped by `OperatingMode` (blank → `"default"`). Duplicate EntityIds keep the last payload.
- The load-flow service can subtract `UpStreamTotalVoltageDrop` from the line voltage (see MV-LF LF-01).
