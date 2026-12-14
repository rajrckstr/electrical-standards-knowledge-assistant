---
doc_id: MV-TW
title: MV Cable Short-Circuit Thermal Withstand (IEC 60949)
calculation: Adiabatic permissible short-circuit current / I²t duty, temperature selection, automatic Isd verification, breaking-capacity verification and CSA increase
microservice: antar-ms-conductor-scc
standards_cited_in_sources: [IEC 60949 Clause 3 and Table 1, IEC 60724 Clause 4.1 Table 1, IEC 60986 Clause 4.1 Table 1, IEC 60502-2, IEC 60228, IEC 60909-0]
---

# MV Cable Short-Circuit Thermal Withstand (IEC 60949)

Calculation: checks whether a selected cable conductor can thermally withstand the prospective short-circuit duty until protection clears the fault. Confluence: *"This does not size the cable from first principles and does not calculate the network short-circuit current."* The calculation receives S from cable sizing and I_fault from the short-circuit module.

## TW-01 · IEC 60949 adiabatic equation

Calculation: the adiabatic thermally permissible short-circuit current I_AD (IEC 60949 Clause 3).

```
I_AD² · t = K² · S² · ln[ (θf + β) / (θi + β) ]
I_AD      = (K · S / √t) · √( ln[ (θf + β) / (θi + β) ] )

Decision: I_fault ≤ I_AD → PASS, otherwise FAIL
```

- Symbol: **K** — Meaning: Material constant; Unit: A·s^0.5/mm²; Source: IEC 60949 Table 1
- Symbol: **S** — Meaning: Nominal conductor cross-section; Unit: mm²; Source: Cable sizing / IEC 60228
- Symbol: **β** — Meaning: Reciprocal of the temperature coefficient of resistance at 0 °C; Unit: K; Source: IEC 60949 Table 1
- Symbol: **θi** — Meaning: Initial conductor temperature before the fault; Unit: °C; Source: Validated pre-fault value, or the normal-operation maximum
- Symbol: **θf** — Meaning: Maximum permissible final temperature; Unit: °C; Source: IEC 60724 / IEC 60986 Cl. 4.1 Table 1
- Symbol: **t** — Meaning: Short-circuit duration / clearing time; Unit: s; Source: Protection/SC study
- Symbol: **Lθ** — Meaning: ln[(θf + β)/(θi + β)]; Source: Calculated
- Symbol: **k_eff** — Meaning: K·√Lθ (optional diagnostic, not an IEC lookup); Unit: A·s^0.5/mm²; Source: Calculated

## TW-02 · Material constants K and β (IEC 60949 Table 1)

Calculation: conductor constants for the supported main-conductor paths (Confluence).

- Material: **Copper** — K (A·s^0.5/mm²): 226; β (K): 234.5; Volumetric heat capacity at 20 °C: 3.45 × 10⁶ J/(K·m³); Resistivity at 20 °C: 1.7241 × 10⁻⁸ Ω·m
- Material: **Aluminium** — K (A·s^0.5/mm²): 148; β (K): 228.0; Volumetric heat capacity at 20 °C: 2.50 × 10⁶ J/(K·m³); Resistivity at 20 °C: 2.8264 × 10⁻⁸ Ω·m

- K and β depend on the material, **not** on the insulation type.
- Aluminium alloy must not be mapped automatically to pure aluminium.
- Code: β comes from `DefaultValues.ConductorBeta[material]` (case-insensitive): **copper 234.5 K, aluminium 228 K**, matching the Confluence table. K is taken from the request field `PhaseCableKFactor`, not looked up in the service.

## TW-03 · Temperature selection (θf and θi)

Calculation: the final and initial conductor temperatures.

The temperature-limit standard is routed by voltage class: **IEC 60724** for the 1 kV and 3 kV classes, and **IEC 60986** for the 6–30 kV classes.

- Conductor insulation: **PVC/B** — Individual CSA: S ≤ 300 mm²; θi (initial design): 70 °C; θf (final limit): 160 °C
- Conductor insulation: **PVC/B** — Individual CSA: S > 300 mm²; θi (initial design): 70 °C; θf (final limit): 140 °C
- Conductor insulation: **XLPE** — Individual CSA: all supported sizes; θi (initial design): 90 °C; θf (final limit): 250 °C
- Conductor insulation: **EPR / HEPR** — Individual CSA: all supported sizes; θi (initial design): 90 °C; θf (final limit): 250 °C

- The 300 mm² threshold applies to **each individual conductor**, not CSA × number of parallel runs.
- The temperature limits apply to durations **up to 5 s**.
- PVC/B (3.6/6 kV) must be rejected when the system voltage exceeds 6 kV. PVC outer sheathing on an XLPE cable is not PVC conductor insulation.
- When the CSA changes, θf is reselected and the limit recalculated. For PVC, moving from 300 to 400 mm² changes θf from 160 to 140 °C.
- Code: θf comes from `GetFinalTemperature`.
  - PVC: by size, using `DefaultValues.PvcSizeThreshold` = **300 mm²**. At or below the threshold θf = **160 °C** (`PvcMaxShortCircuitTemperatureUpToThreshold`); above it θf = **140 °C** (`PvcMaxShortCircuitTemperatureAboveThreshold`).
  - Otherwise: `DefaultValues.MaxShortCircuitTemperature[insulation]`, which is **XLPE 250 °C and EPR 250 °C** (code comment: IEC 60986 Table 1). Insulation strings are `ConductorInsulationType` "XLPE", "EPR" and "PVC".
  - θi is the request's `ConductorTemperature`. If θi ≥ θf, then Lθ = 0 and the cable can never pass.
  - Missing or unsupported material, insulation or θi produces `INVALID_CONDUCTOR_*` errors (no defaults).

## TW-04 · Permissible thermal duty k2s2 (code)

Calculation: the permissible I²t used by both the Automatic and the Manual modes.

```
S_total = ConductorSize × NumberOfConductors
k2s2    = K² × S_total² × Lθ,    Lθ = ln[ (θf + β) / (θi + β) ]
```

- θf is evaluated from the per-conductor `ConductorSize`.
- With equal sharing, `K²(n·S)²Lθ ≥ I²t` is algebraically the same as the Confluence per-conductor check `K²S²Lθ ≥ (I/n)²t`.

## TW-05 · Automatic mode – first loop: Isd / Tsd verification

Calculation: short-time setting check against the cable thermal duty.

```
Isd list = breaker IsdSettingsList filtered to Isd ≥ Ik2min (network parameter "IK2Min"), sorted descending
tsd      = first value of TsdSettingsList
PASS if  k2s2 > Isd² × tsd   for the first (largest) Isd that satisfies it → UsedIsd
```

- If no Isd passes, the CSA increases to the next `CsaLookup` entry, keyed by `CableNumber × Size` and strictly greater than the current total. The check then repeats.
- No further size gives `MAX_SIZING_REACHED`.
- No valid Isd gives `NO_VALID_ISD`, and tsd ≤ 0 gives `INVALID_TSD`.
- A cable with no matching breaker is reported as passing without verification. The README warns not to treat that result as verified thermal adequacy.

## TW-06 · Automatic mode – second loop: breaking-capacity duty

Calculation: cable check against the breaker breaking current Ibc for time tbc.

```
Required duty:  I²t_req = Ibc² × tbc
If HasLimitationCurve:  PASS if k2s2 ≥ Ibc² × tbc, otherwise resize (TW-07)
If no limitation curve: always resize via TW-07
```

## TW-07 · Required CSA for breaking-capacity duty (resize formula)

Calculation: the minimum conductor CSA that satisfies Ibc²·tbc.

```
S_required = √(Ibc² × tbc) / (K × √Lθ)
```

- The next CSA greater than S_required comes from `CsaLookup`. Each candidate is re-checked with its own Lθ (`k2s2 ≥ Ibc² × tbc`), because θf can drop with size (PVC above 300 mm²).
- If no single conductor fits, the number of parallel conductors n increases and `S_required / n` is tried. The maximum is **n = 19** (`MaxParallelConductorCount`). If nothing fits, the result is `MAX_SIZING_REACHED`.

## TW-08 · Worked examples (Confluence)

Calculation: IEC 60949 worked examples for an 11 kV cable class, S = 240 mm², θi = 90 °C, θf = 250 °C (XLPE) and t = 1 s.

- Case: **Cu/XLPE, I_fault = 30 kA** — K: 226; β: 234.5; Lθ: ln(484.5/324.5) = 0.400832; I_AD: (226 × 240 / √1) × √0.400832 ≈ **34.34 kA**; Result: 30 kA < 34.34 kA → **PASS**
- Case: **Al/XLPE** — K: 148; β: 228; I_AD: ≈ **22.68 kA** (k_eff ≈ 94.48)

Parallel-run example (Cu, PVC 70/160 °C, 2 × 185 mm² per phase, total fault 10,000 A, clearing time 0.20 s):
- Use S = 185 mm² (not 370 mm²) and θf = 160 °C per conductor.
- With equal sharing, each conductor carries 5,000 A, so `Wcalc = 5,000² × 0.20 = 5,000,000 A²s`.
- `Wlim (per 185 mm²) = 452,660,902.829 A²s`, so Wcalc ≤ Wlim → **PASS**.
- Do not divide the relay operating current by the number of parallel runs.
