---
doc_id: MV-PD
title: MV Protection Device Parameters (Circuit Breaker, Fuse, Switch) and Isd/Tsd Coordination
calculation: Voltage validation, breaking capacity by pole configuration, minimum rated current, short-time withstand, making capacity and level-based short-time setting coordination
microservice: antar-ms-breaker-service
standards_cited_in_sources: []
---

# MV Protection Device Parameters (Circuit Breaker, Fuse, Switch) and Isd/Tsd Coordination

Calculation: the breaker service derives the minimum required ratings of MV circuit breakers, fuses and switches from upstream short-circuit results (MV-SCC). It also coordinates breaker short-time settings (Isd, Tsd) across network levels.

## PD-01 · Voltage validation

Calculation: the accepted line-to-line voltage range for protection devices.

```
1000 V ≤ LineToLineVoltage ≤ 52000 V      (otherwise ArgumentException "Invalid Line to Line voltage")
```

## PD-02 · Breaking capacity by pole configuration (circuit breaker)

Calculation: `CubicleBreakingCapacity`, i.e. which fault current the breaker must break.

- Poles: **3P3T, 4P3T, 4P4T** — Breaking capacity: UpIk3Max
- Poles: **2P2T** — Condition: AllowedPolarities = "2P+PE" (`Polarity.TwoP_PE`); Breaking capacity: UpIk2Max
- Poles: **1P1T, 2P1T** — Condition: AllowedPolarities = "P+N+PE" (`Polarity.P_N_PE`); Breaking capacity: UpIk1Max
- Poles: **other** — Breaking capacity: ArgumentException "Unknown pole type"

- The circuit breaker also reports `BreakingCapacity1P = UpIk1Max`.

## PD-03 · Minimum rated current (over-rating factor)

Calculation: the minimum rated current of the circuit breaker.

```
I_base       = CubicleRatedCurrent  if CubicleRatedCurrent > 0, else RatedCurrent
MinRatedCurrent = I_base × OverRatingFactor          valid only for 0 < OverRatingFactor ≤ 10
```

- If the factor is outside that range, the service throws *"Overrating factor is not in the permissible range"*.
- Fuses and switches use `MinRatedCurrent = I_base` (no over-rating factor).

## PD-04 · Short-time withstand, making capacity and SC protection rating

Calculation: the other device ratings.

```
ShortTimeWithstandCurrent  = UpIk3Max
ShortTimeWithstandDuration = 1 s           (constant)
CubicleRatedVoltage        = LineToLineVoltage
MinSCProtRating (CB)       = 10 × CubicleRatedCurrent
CubicleBreakingCapacity (fuse/switch) = UpIk3Max
MinMakingCapacity (fuse/switch)       = UpIk3MaxPeakCurrent
```

## PD-05 · Isd / Tsd setting coordination across network levels

Calculation: choosing short-time pickup (Isd) and delay (Tsd) settings for MV circuit breakers (entity type "mv-circuit-breaker"), level by level (`LevelAtNetwork` ascending, root first).

```
Adjustable setting range = { round(min + i × step, 2) | i = 0 … round((max − min)/step) }

Root level:       choose max value v with  v ≤ range max (adjustable) or v ≤ upper bound (fixed)
Lower levels:     choose max value v with  v < bound from the level above  (strictly less)
Isd constraints:  v ≤ VerifiedShortTimeWithStandCurrent  and  v ≥ UpIKE2Emin
Tsd constraints:  v ≤ VerifiedShortTimeWithStandDuration and  v ≥ 0
```

- After each level, the bounds for the next level become the **minimum** coordinated Isd and Tsd in that level.
- A fixed (non-adjustable) setting uses its `DefaultValue` and is valid only if it meets the same constraints.

## PD-06 · Fallback when coordination fails

Calculation: values returned when no valid Isd or Tsd satisfies the bounds.

```
Isd = UpIKE2Emin,   Tsd = 0,   isCoordinated = false
```

- A skip reason is returned, for example *"no ShortTimeWithstandCurrent value satisfies the coordination bounds; excluded from level coordination."*
- Devices that are not coordinated do not tighten the bounds for the next level.
