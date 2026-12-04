# LastMile Optimizer - Presenter Guide

**Course:** Cloud Computing and Virtualisation  
**School:** Saint Jean Ingénieur  
**Presenters:** NANA IVANA and ENOW EWEH  
**Deck:** `LastMile_Optimizer_CloudComputing.pptx` (16 slides, 20 minutes including demo)

The detailed speaking notes are inside the PPTX in the Notes pane. This guide is the quick rehearsal sheet.

## Timing

| Slide | Content | Target | Running total |
| --- | --- | ---: | ---: |
| 1 | Title and framing | 0:35 | 0:35 |
| 2 | The problem | 1:00 | 1:35 |
| 3 | The gap and three outcomes | 0:50 | 2:25 |
| 4 | Scope and boundaries | 0:40 | 3:05 |
| 5 | Methodology | 1:30 | 4:35 |
| 6 | Architecture | 1:45 | 6:20 |
| 7 | Infrastructure | 1:15 | 7:35 |
| 8 | Data and storage | 1:05 | 8:40 |
| 9 | Geospatial processing | 1:15 | 9:55 |
| 10 | Hotspot insight | 1:20 | 11:15 |
| 11 | Model and features | 1:05 | 12:20 |
| 12 | Results and honesty | 1:00 | 13:20 |
| 13 | Live demo | 3:00 | 16:20 |
| 14 | What the system delivers | 1:00 | 17:20 |
| 15 | Limits and next steps | 0:45 | 18:05 |
| 16 | Conclusion and Q&A | 0:35 | 18:40 |

This leaves about 1:20 for transitions and questions inside a 20-minute slot.

## Suggested split

- **Ivana:** slides 1-7, then lead the MinIO and application steps in the demo.
- **Eweh:** slides 8-12, then lead the API, MongoDB history and Spark UI steps.
- **Both:** return for slides 14-16 and take questions.

Adjust the split to your own comfort, but rehearse the handoff at slide 13 so it does not feel improvised.

## Numbers to know cold

- 43,739 cleaned delivery rows
- 46,383 delivery attempts; 42,583 geo-valid attempts
- 1,030,497 GPS points; 987,914 GPS segments
- 17,545 routes; 145 zones; 40 hotspots (18 Critical, 22 High)
- 17.77% primary failure rate
- 34,163 train / 8,420 test rows
- PR-AUC 0.214 (baseline 0.178); ROC-AUC 0.573 (random 0.500)
- 41/41 data validation checks passed
- Model size about 0.07 MB

## Delivery rules

1. Do not read the slides. Use the Notes pane and the numbers above.
2. Explain the **why** before the **what**: problem, decision, then implementation.
3. Keep the honesty line: the model is a triage signal, not production automation.
4. At slide 13, switch from explanation to demonstration. Follow the demo runbook.
5. If the demo fails, do not debug live. Show `/health` and `/history`, then move on.
6. Do not claim cost savings. Claim a verified end-to-end prototype.

## Likely questions

**Why not Kubernetes?**  
Compose matches the academic scope and still demonstrates isolation, service discovery, healthchecks, volumes and reproducibility. Kubernetes would add operational overhead without improving the core result.

**Why is ROC-AUC only 0.573?**  
The available pre-departure features are limited and the GPS data is partly synthetic. The result is a modest signal. We present it honestly and list stronger features and temporal validation as next steps.

**Why not use the GPS trajectories as features?**  
They are recorded after the attempt. Using them would leak the outcome and make the model unusable before departure.

**Is the hotspot map causal?**  
No. It is descriptive. It shows where failures concentrate, not why. The 10-attempt minimum reduces noise from tiny zones.

**What is actually cloud-native?**  
Object storage, containerised services, service discovery, health-gated startup, externalised configuration, batch/online separation and reproducible deployment.

**What would you do next?**  
Temporal validation, real telematics and traffic data, calibration, drift monitoring, dispatch integration and a controlled pilot.
