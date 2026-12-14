---
doc_id: MV-CS
title: MV Cable Sizing / Current-Carrying Capacity (IEC 60502-2 and NFC)
calculation: Required current Iz′ with correction factors, CSA selection from the ampacity table, parallel cables and iteration
microservice: antar-ms-cable-sizing
standards_cited_in_sources: [IEC 60502-2 Annex B (Tables B.2–B.23), IS 7098 Part 2, NFC]
---

# MV Cable Sizing / Current-Carrying Capacity (IEC 60502-2 and NFC)

Calculation: the cable-sizing service selects the MV cable cross-section (CSA) and the number of parallel cables. It compares the design current, corrected by derating factors, with the current-carrying-capacity table supplied in the request. The design standard code is `Constants.IEC` = **"IEC_60502_2"** (the default when `DesignStandard` is null) or `Constants.NFC` = **"NFC_13_200"**. The NFC correction-factor keys are "52K1" … "52K17".

## CS-01 · IEC 60502-2 basis and scope (Confluence)

Calculation context: the MV cable sizing method based on IEC 60502-2.

- IEC 60502-2 covers extruded-insulation power cables from 6 kV (Um = 7.2 kV) up to 30 kV (Um = 36 kV). It applies to above-ground and underground installation, for single-core or multi-core cables with nominal voltage > 1000 V AC and < 36000 V AC.
- Base ambient temperature Ta: **30 °C above ground** and **20 °C underground**. The base and operating conductor temperatures come from the conductor/insulation type (Tables B.2–B.9).
- Base current rating: Tables B.2–B.9. Ratings are available only for **16 mm² to 400 mm²**; for other sizes the "Base" field is 0. The cable must be shielded (and unarmoured if single-core).
- Underground base conditions: burial depth **0.8 m** and soil thermal resistivity **1.5 K·m/W**.
- Feature notes (PI-Q4-2025): IEC 60502-2 (IS 7098 Part 2) is required for MV installations ≤ 33 kV. The grouping factor is a manual user input. The temperature factor is mandatory. Depth and soil factors are "not needed" (the user may add an additional factor manually). Iz comes from the Annex tables.

## CS-02 · Correction factors (IEC path)

Calculation: the combined derating factor F for the IEC design standard.

Confluence factor definitions:

- Factor: **Ca** — Meaning: Ambient temperature; IEC 60502-2 table: B.10 (air) / B.11 (ground)
- Factor: **Cg** — Meaning: Grouping; IEC 60502-2 table: B.18 – B.23
- Factor: **Cd** — Meaning: Burial depth other than 0.8 m; IEC 60502-2 table: B.12 (direct buried) / B.13 (ducts)
- Factor: **Cr** — Meaning: Soil thermal resistivity other than 1.5 K·m/W; IEC 60502-2 table: B.14 – B.17

Code:

```
F = F_temperature × F_group × F_custom × (F_soil × F_depth)
F_custom = CustomAdditionalDeratingCf if > 0, else 1
F_soil × F_depth = 1 in the first iteration (CSA not yet known), then looked up for the current CSA
```

Code table-lookup rules (a factor may also be passed as a single number):
- Temperature: the first row with `AmbientTemperature ≥ cable AmbientTemperature`.
- Group: the row with `NumberOfCables = min(N_total, last row's NumberOfCables)`, where `N_total = NumberOfCables + AdditionalLoadedCircuitsCount`.
- Soil and depth: the first row with `CrossSectionArea ≥ current CSA`.
- A missing table gives a factor of 1.

## CS-03 · Correction factors (NFC path)

Calculation: the combined derating factor F for the NFC design standard.

```
F = Π K_i   over all supplied correction factors (K1 … K17), each factor > 0 (otherwise 1)
```

- K3, K4, K5, K6, K9, K15 and K17 are looked up by the number of cables N_total:
  - exact match;
  - otherwise the nearest lower entry when N is between the table min and max;
  - 1 when N ≤ min;
  - the last entry when N ≥ max.

## CS-04 · Required current per cable Iz′ (Izth)

Calculation: the required tabulated current per cable after derating.

```
Iz′ = K3 × Ib / (F × N)          with K3 = 1 in the MV path  →  Iz′ = Ib / (F × N)
```

- Ib = `DesignCurrent`, N = number of parallel cables, F = combined factor (CS-02 or CS-03).

## CS-05 · CSA selection and automatic parallel cables

Calculation: the CSA chosen from the current-carrying-capacity table.

```
A_maxPermissible = min(MaxPermissableArea, largest CSA in table)   (table max if MaxPermissableArea ≤ 0)
I_max = max CurrentRating over rows with CSA ≤ A_maxPermissible
If Iz′ > I_max:
    div = ⌈Iz′ / I_max⌉
    N   = N × div
    Iz′ = Iz′ / div
CSA = first table row with CurrentRating ≥ Iz′
```

## CS-06 · Iterative convergence

Calculation: repeating the sizing until the result is stable.

- Up to **10 iterations**. Each iteration:
  1. Recompute the group factor if the total cable count changed.
  2. Apply the soil and depth factors for the current CSA (IEC only).
  3. Recompute Iz′ and reselect the CSA and N.
- Stop when the CSA and N are unchanged.

## CS-07 · MV cable sizing outputs

Calculation: response fields for each cable.

- `PhaseCableCrossSectionArea` (CSA), `NumberOfCables` (N), `Iz` (= the final Iz′), `PhaseCableKfactor` (the request `KFactor`, passed through), `CrossSectionAreaReferenceTable`.
- The factor values and reference tables used (temperature, group, soil, depth, or the NFC list).
