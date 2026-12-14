---
doc_id: MV-CAR
title: MV Cable Conductor AC Resistance (IEC 60287-1-1)
calculation: Temperature-corrected DC resistance, skin effect, proximity effect and final AC resistance of the phase conductor
microservice: antar-ms-impedance-service
standards_cited_in_sources: [IEC 60228, IEC 60287-1-1]
---

# MV Cable Conductor AC Resistance (IEC 60287-1-1)

Calculation: the AC resistance R′L of an MV cable phase conductor. It is the resistance input to the sequence-impedance calculation (MV-CSI). The chain is: R20 → R′ (temperature) → ys (skin) and yp (proximity) → R′L.

Design rule (Confluence): *the sequence-impedance engine must not apply skin- and proximity-effect corrections again; that would double-count these effects.*

## CAR-01 · DC resistance at 20 °C (R20)

Calculation: the base DC conductor resistance.

- Source: IEC 60228 or validated manufacturer data (Confluence).
- Code: looked up in `DefaultValues.resistanceData` by (cross-section in mm², conductor material). The table gives Ω/km, and the code divides by 1000 to get **Ω/m**.
- Cross-section input is in m², converted with `× 1e6` and rounded to mm² for the lookup.
- A missing table entry throws *"No DC resistance data found for cross-section … and material …"*.

`DefaultValues.resistanceData`, R20 in Ω/km (antar-business-layer):

- R20 at CSA **16 mm²** — copper: 1.150 Ω/km; aluminium: 1.910 Ω/km
- R20 at CSA **25 mm²** — copper: 0.727 Ω/km; aluminium: 1.200 Ω/km
- R20 at CSA **35 mm²** — copper: 0.524 Ω/km; aluminium: 0.868 Ω/km
- R20 at CSA **50 mm²** — copper: 0.387 Ω/km; aluminium: 0.641 Ω/km
- R20 at CSA **70 mm²** — copper: 0.268 Ω/km; aluminium: 0.443 Ω/km
- R20 at CSA **95 mm²** — copper: 0.193 Ω/km; aluminium: 0.32 Ω/km
- R20 at CSA **120 mm²** — copper: 0.153 Ω/km; aluminium: 0.253 Ω/km
- R20 at CSA **150 mm²** — copper: 0.124 Ω/km; aluminium: 0.206 Ω/km
- R20 at CSA **185 mm²** — copper: 0.0991 Ω/km; aluminium: 0.164 Ω/km
- R20 at CSA **240 mm²** — copper: 0.0754 Ω/km; aluminium: 0.125 Ω/km
- R20 at CSA **300 mm²** — copper: 0.0601 Ω/km; aluminium: 0.1 Ω/km
- R20 at CSA **400 mm²** — copper: 0.047 Ω/km; aluminium: 0.0778 Ω/km
- R20 at CSA **500 mm²** — copper: 0.0366 Ω/km; aluminium: 0.0605 Ω/km
- R20 at CSA **630 mm²** — copper: 0.0283 Ω/km; aluminium: 0.0469 Ω/km

Only these 14 sizes are supported. Any other CSA throws the "No DC resistance data found" error.

## CAR-02 · Temperature-corrected DC resistance R′

Calculation: DC resistance at the study conductor temperature θ.

```
R′ = R20 × [1 + α20 × (θ − 20)]
```

- α20 is the material temperature coefficient (code: `DefaultValues.alpha[material]`): **copper 0.00393 /°C, aluminium 0.00403 /°C**.
- Code computes two values:
  - **R′min** at `DefaultValues.ConductorMinTemperature` = **20 °C**, used for maximum fault current. Because θ − 20 = 0, R′min = R20.
  - **R′max** at the cable's `ConductorTemperature` (study temperature), used for minimum fault current.

## CAR-03 · Skin-effect factor ys

Calculation: IEC 60287-1-1 skin-effect factor.

```
xs² = (8πf / R′) × 10⁻⁷ × ks        →  xs = √(8πf / R′ × 10⁻⁷ × ks)

ys = xs⁴ / (192 + 0.8 xs⁴)                 for xs ≤ 2.8
ys = −0.136 − 0.0177 xs + 0.0563 xs²       for 2.8 < xs ≤ 3.8   (code)
ys = 0.354 xs − 0.733                      for xs > 3.8         (code)
```

- R′ is in Ω/m and f is the network frequency (Hz).
- ks = `DefaultValues.Ks` = **1** (a single value for every conductor construction). Confluence says ks comes from IEC 60287-1-1 conductor-construction data.
- Confluence only gives the first branch (normal range 0 < xs ≤ 2.8). The code also implements the two higher branches.

## CAR-04 · Proximity-effect axis spacing s

Calculation: the conductor axis spacing s used by the proximity-effect formula.

- Conductor type / layout: **multi_core, symmetrical** — s: s = d12 (L1–L2 centre distance)
- Conductor type / layout: **multi_core, asymmetrical (d23 > 0 and d23 ≠ d12)** — s: s = √(d12 × d23)
- Conductor type / layout: **single_core, in_trefoil or flat_touching** — s: s = d12
- Conductor type / layout: **single_core, flat_spaced** — s: s = √(d12 × d23)
- Conductor type / layout: **anything else** — s: `InvalidOperationException` (not supported)

## CAR-05 · Proximity-effect factor yp

Calculation: IEC 60287-1-1 proximity-effect factor for three-core / three single-core circular conductors.

```
xp² = (8πf / R′) × 10⁻⁷ × kp
F   = xp⁴ / (192 + 0.8 xp⁴)
yp  = F × (dc/s)² × [ 0.312 (dc/s)² + 1.18 / (F + 0.27) ]
```

- dc = conductor diameter = 2 × rL, where rL = √(4A/π) / 2 and A is the conductor cross-section in m².
- kp = `DefaultValues.Kp` = **1** (a single value for every conductor construction). Confluence says kp comes from IEC 60287-1-1 conductor-construction data.

## CAR-06 · Final AC conductor resistance R′L

Calculation: the AC resistance passed to the sequence-impedance block.

```
R′L = R′ × (1 + ys + yp)        [Ω/m in code]
```

- Two values are computed: R′L,min (from R′min) and R′L,max (from R′max).
- Confluence describes the per-unit-length outputs in Ω/km and recommends computing internally in Ω/m, then multiplying by 1000 to get Ω/km.
