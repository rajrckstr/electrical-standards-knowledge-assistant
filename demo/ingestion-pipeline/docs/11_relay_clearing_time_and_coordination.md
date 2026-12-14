---
doc_id: MV-RLY
title: Relay IDMT Trip Time, Fault Clearing Time, Cable Thermal Stress and Protection Coordination (Manual mode)
calculation: IEC IDMT trip time, high-set stage, relay accuracy allowance, complete clearing time, Wcalc vs Wlim and primary/backup coordination gap
microservice: antar-ms-conductor-scc
standards_cited_in_sources: [IEC 60255-151, IEC 60949]
---

# Relay IDMT Trip Time, Fault Clearing Time, Cable Thermal Stress and Coordination (Manual mode)

Calculation: in **Manual** validation mode, the conductor-scc service checks the cable thermal stress against the **relay** settings of the primary circuit breaker and, if present, the upstream (backup) breaker. It also checks primary/backup time coordination.

## RLY-01 · IEC IDMT inverse-time trip time

Calculation: the trip time of an inverse-time overcurrent stage (IEC 60255-151 coefficients, as cited in code).

```
t = TMS × A / ( (I / I_pickup)^P − 1 )        only if I > I_pickup (otherwise no trip)
```

- Curve: **Normal Inverse** — Code: NI; A: 0.14; P: 0.02
- Curve: **Very Inverse** — Code: VI; A: 13.5; P: 1
- Curve: **Extremely Inverse** — Code: EI; A: 80; P: 2

## RLY-02 · High-set stage and relay trip selection

Calculation: the relay trip time across all stages that see the fault.

```
For each stage: candidates = { IDMT time (RLY-01) if I > pickup ;  HighSetDelay if HighSetEnabled and I ≥ HighSetPickup }
Relay trip time = minimum candidate over all stages
```

- A **phase fault** uses the phase stage only. An **earth fault** uses the phase stage **and** the earth stage.
- The selected trip records whether an earth stage produced it.

Setting ranges (pickups are entered in A and checked in kA):

- Setting: **Pickup** — Range: 0.05 – 5 kA
- Setting: **TMS** — Range: 0.01 – 1
- Setting: **High-set pickup** — Range: 0.05 – 40 kA
- Setting: **High-set delay** — Range: 0 – 600 s

A setting outside its range gives *"Relay settings are out of range"*. Missing settings give *"Relay settings are missing or incomplete"*.

## RLY-03 · Relay accuracy allowance and complete clearing time

Calculation: total fault clearing time used for the thermal stress check.

```
B          = max( 0.05 × t_relay ,  0.025 s (phase stage) | 0.030 s (earth stage) )
t_clearing = t_relay + B + C + D
C = CB breaking time = 0.06 s,   D = trip-path delay = 0.0 s
```

- These are fixed constants (`ClearingTime`), not user inputs.

## RLY-04 · Cable thermal stress check (Wcalc vs Wlim)

Calculation: let-through energy compared with the cable thermal limit.

```
Wcalc = Ik² × t_clearing
Wlim  = K² × (ConductorSize × NumberOfConductors)² × ln[ (θf + β) / (θi + β) ]     (k2s2, see MV-TW TW-04)
PASS if Wcalc ≤ Wlim,  FAIL otherwise,  NOT_VERIFIED if Wlim is unavailable
```

Fault currents used:
- **Phase fault:** Ik = network parameter `IK3MaxParam` = "IK3Max".
- **Earth fault:** Ik = max("IK2EL2Max", "IK2EL3Max") (`IK2EL2MaxParam`, `IK2EL3MaxParam`).
- Status strings (`ManualStatus`): "PASS", "FAIL", "NOT VERIFIED" and "NOT APPLICABLE".

Messages:
- *"Cable is protected by both Primary and Backup CB"*
- *"Cable is protected by the Primary CB"*
- *"Warning: Primary CB doesn't protect the cable"*
- *"Warning: Backup CB doesn't protect the cable"*

## RLY-05 · Primary/backup coordination gap

Calculation: time grading between the backup (upstream) relay and the primary breaker clearing.

```
earliest_backup_trip = t_backup − B_backup        (B from RLY-03, using the backup stage type)
CoordinationGap      = earliest_backup_trip − t_clearing,primary
PASS if 0.1 s ≤ CoordinationGap ≤ 10 s
```

- If the backup relay never picks up, coordination = PASS.
- Without upstream relay settings, backup and coordination are NOT_APPLICABLE.
- On failure the message is *"Warning: Protection coordination is not there between Backup CB and Primary CB"*.

## RLY-06 · Worked example (computed from RLY-01…RLY-04)

Calculation: NI curve, I = 10,000 A, I_pickup = 1,000 A, TMS = 0.1, phase stage.

```
t_relay    = 0.1 × 0.14 / (10^0.02 − 1) = 0.2971 s
B          = max(0.05 × 0.2971, 0.025) = 0.025 s
t_clearing = 0.2971 + 0.025 + 0.06 = 0.3821 s
Wcalc      = 10,000² × 0.3821 ≈ 3.82 × 10⁷ A²s
```

- Compare Wcalc with Wlim of the cable. For example, Wlim (Cu, 185 mm², PVC 70/160 °C) = 452,660,902.829 A²s, so this case passes.
