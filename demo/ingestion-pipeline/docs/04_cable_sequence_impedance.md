---
doc_id: MV-CSI
title: MV Cable Sequence Impedance (IEC TR 60909-2 Table 7, IEC 60909-3)
calculation: Per-unit-length and section positive, negative and zero-sequence impedance of MV cables, including the both-end-earthed sheath (Case 3) branch
microservice: antar-ms-impedance-service
standards_cited_in_sources: [IEC TR 60909-2 (2008) §2.5 Table 7 Eq. 10, 11, 15, 16, IEC 60909-3 (2009) Eq. 36 and Clause 8/8.1, IEC 60909-0, IEC 60502-2, IEC 60287]
---

# MV Cable Sequence Impedance (IEC TR 60909-2 Table 7, IEC 60909-3)

Calculation: per-unit-length Z′1, Z′2 and Z′0 of an MV cable, and the section values Z1, Z2 and Z0. The process is a decision-driven engine (Confluence): *cable construction → conductor AC resistance → geometry → earth-return conditions → sheath/screen presence → bonding arrangement → armour participation → applicable IEC branch.*

Core principle (Confluence): **the zero-sequence model must follow the actual fault-current return path.** Z0 must not be treated as an arbitrary multiple of Z1.

## CSI-01 · Common electromagnetic constants

Calculation: constants shared by all cable sequence-impedance equations.

```
ω  = 2πf                  (code: DefaultValues.Omega × NetworkFrequency, with Omega = 2π)
μ0 = 4π × 10⁻⁷ H/m        (code: DefaultValues.PermeabilityOfFreeSpace = 4π × 1e-7 H/m; same value in Confluence)
rL = √(4A/π) / 2          (phase-conductor radius from cross-section A in m²)
```

## CSI-02 · Equivalent geometric mean distance d (GMD)

Calculation: equivalent phase spacing d used in the IEC TR 60909-2 cable equations. The general definition is `d = (d12 × d13 × d23)^(1/3)`.

- Arrangement (code `ConductorType` / `ConductorLayout`): **multi_core, symmetrical** — d used in code: d = d12
- Arrangement (code `ConductorType` / `ConductorLayout`): **multi_core, asymmetrical (d23 or d13 set and ≠ d12)** — d used in code: d = ∛(d12 × d23 × d13)
- Arrangement (code `ConductorType` / `ConductorLayout`): **single_core, in_trefoil** — d used in code: d = d12
- Arrangement (code `ConductorType` / `ConductorLayout`): **single_core, flat_touching** — d used in code: d = d12
- Arrangement (code `ConductorType` / `ConductorLayout`): **single_core, flat_spaced** — d used in code: d = ∛(d12 × d23 × (d12 + d23))
- Arrangement (code `ConductorType` / `ConductorLayout`): **other** — d used in code: `InvalidOperationException`

Confluence data rules:
- Use centre-to-centre spacing, not surface clearance.
- For multicore cables, use the internal core pitch. **Do not use the overall multicore cable diameter as d.**

**Implementation note.** For "3 × single-core, flat equal adjacent spacing", the Confluence geometry table gives `d = (2s³)^(1/3) = 1.2599 s`. The code returns `d = d12` for the `flat_touching` layout.

## CSI-03 · Equivalent earth penetration depth δ

Calculation: earth-return depth for zero-sequence calculations (IEC 60909-3 Eq. 36).

```
δ = 1.851 / √(ω × μ0 / ρ)        [m]
```

- 1.851 = `ImpedanceConstants.EarthPenetrationDepthFactor`.
- ρ is the **electrical soil resistivity (Ω·m)**. In code it is looked up from `SoilType` in `DefaultValues.SoilElectricalResistivity` ("as per IEC 60909-3 Table 2"), and an unknown soil type throws *"Unsupported soil type"*. Confluence prefers a measured or project value of ρ.

- SoilType (code): **granite** — ρ (Ω·m): 10000
- SoilType (code): **rocks** — ρ (Ω·m): 6500
- SoilType (code): **stonysoil** — ρ (Ω·m): 2000
- SoilType (code): **drysand** — ρ (Ω·m): 700
- SoilType (code): **wetsand** — ρ (Ω·m): 135
- SoilType (code): **farmland** — ρ (Ω·m): 75
- SoilType (code): **clay** — ρ (Ω·m): 30
- SoilType (code): **marshysoil** — ρ (Ω·m): 20

- **δ is not the physical burial depth.** `StandardizedBurialDepth` must never be mapped to δ, and δ can be hundreds or thousands of metres.
- `SoilThermalResistivity` (K·m/W, used for ampacity) is **not** the electrical soil resistivity ρ.

## CSI-04 · Base positive-sequence impedance Z′1 (IEC TR 60909-2 Eq. 10)

Calculation: base positive-sequence impedance per unit length, with no both-end-earthed sheath.

```
Z′1 = R′L + j × (ω μ0 / 2π) × [ 1/4 + ln(d / rL) ]
R′1 = R′L
X′1 = (ω μ0 / 2π) × [ 1/4 + ln(d / rL) ]
```

- R′L is the AC resistance from MV-CAR. Code produces R′1,min (minimum conductor temperature) and R′1,max (study temperature). X′1 is the same for both.
- Confluence: a GMR value must not automatically replace rL, because the explicit 1/4 term already represents internal inductance (otherwise it would be double-counted).

## CSI-05 · Negative-sequence impedance Z′2

Calculation: negative-sequence impedance of a passive symmetrical cable.

```
Z′2 = Z′1     →  R′2 = R′1,  X′2 = X′1
Z′2S = Z′1S   (in the both-end-earthed sheath branch)
```

## CSI-06 · Base zero-sequence impedance Z′0 (IEC TR 60909-2 Eq. 11)

Calculation: base zero-sequence impedance per unit length, including the earth return.

```
R′0 = R′L + 3 ω μ0 / 8
X′0 = (ω μ0 / 2π) × [ 1/4 + 3 ln( δ / ∛(rL × d²) ) ]
Z′0 = R′0 + j X′0
```

- This is the base result *before* the both-end-earthed metallic sheath/screen case is applied.

## CSI-07 · Sheath/screen and armour branch decision

Calculation: which sequence-impedance equations apply.

- Cable condition: **No metallic sheath/screen** — Positive sequence: Eq. (10); Zero sequence: Eq. (11)
- Cable condition: **Sheath/screen not earthed at both ends** — Positive sequence: Do not force Case 3; Zero sequence: Validated project/manufacturer method if required
- Cable condition: **Sheath/screen earthed at both ends** — Positive sequence: Eq. (15); Zero sequence: Eq. (16)
- Cable condition: **Steel armour materially in the fault-return path** — Positive sequence: Validated project/manufacturer data; Zero sequence: Validated data / IEC 60909-3 Clause 8/8.1

Code switches to Case 3 only when **all** of these are true:
- `ConductorType = single_core`
- `SheathPresent = true`, `SheathEarthedAtBothEnds = true` and `SheathBondingArrangement = "BothEnds"`
- `SheathInnerRadius > 0`, `SheathOuterRadius > 0` and `SheathResistancePerUnitLength > 0`

Otherwise the base Eq. (10)/(11) results are kept. Code comment: *"A common sheath of a multicore cable carries no positive-sequence current."*

Armour (Confluence):
- **Never use the IEC 60287 armour loss factor λ2 as a Z0 correction.** λ2 belongs to the current-rating/loss calculation.
- If armour does not participate electrically, no armour correction is applied.

## CSI-08 · Positive sequence with sheath earthed at both ends (Case 3, Eq. 15)

Calculation: positive-sequence impedance Z′1S with a closed sheath/screen return.

```
rSm  = 0.5 × (rSi + rSa)                       (sheath mean radius)
A    = (ω μ0 / 2π) × ln(d / rSm)               (coupling quantity)
Z′1S = Z′1 + A² / (R′S + jA)
R′1S = R′1 + A² R′S / (R′S² + A²)
X′1S = X′1 − A³ / (R′S² + A²)
```

- Code form: `Z′1S = Z′1 − Z′m² / Z′S`, with `Z′m = jA` and `Z′S = R′S + jA`. This is algebraically the same expression.
- Both R and X change, so Eq. (10) is **not** the final Z1 in this branch.
- R′S is the sheath resistance per unit length (`SheathResistancePerUnitLength`). Confluence says it must come from actual data and must not be invented.

## CSI-09 · Zero sequence with sheath earthed at both ends (Case 3, Eq. 16)

Calculation: zero-sequence impedance Z′0SE including sheath and earth return.

```
B     = ω μ0 / 8 + j (ω μ0 / 2π) × ln( δ / ∛(rSm × d²) )
Z′S   = R′S + 3 ω μ0 / 8 + j 3 (ω μ0 / 2π) × ln( δ / ∛(rSm × d²) )
Z′0SE = Z′0 − 3 B² / Z′S
R′0SE = Re(Z′0SE),  X′0SE = Im(Z′0SE)
```

- Code evaluates this for both the min-temperature and max-temperature Z′0, so X′0 can differ between the min and max sets in this branch.

## CSI-10 · Section impedance (per-unit-length × length)

Calculation: cable section sequence impedance used by the network/fault engine.

```
Z1,section = Z′1 × L      Z2,section = Z′2 × L      Z0,section = Z′0 × L
```

Code (`CalculateCableSequences`), with per-metre values multiplied by `Length`:
- RPhTotal = R′1,max × L
- R1phTotal = R′1,min × L
- XPhTotal = X′1 × L
- R0Max/R0Min/X0Max/X0Min totals = the corresponding Z′0 parts × L

**Implementation note.** `CalculateSectionImpedance` and `CalculateParallelSectionImpedance` accept `numberOfCables` but currently **do not divide by it**. The code carries the comment *"TODO: confirm with SME whether parallel cables (numberOfCables) divide the section impedance."*
