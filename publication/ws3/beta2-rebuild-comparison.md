# Current β2 rebuild versus the 2023 legacy expansion

December 2, 2026

On the frozen publication inputs, the current β2 planner proposes **2,111 compartment-specific reaction copies**. The saved energy screen removes seven and retains **2,104**, of which **236 can carry flux before gapfill**. The 2023 legacy β2 archive added **5,067 reaction IDs**, of which **2,029 could carry flux** under its saved exchange bounds. The builds use different parent models and annotation sources. The historical count is therefore a comparison point, not a validated target. [Current measurement](../manuscript/draft-v2-results/pool-reuse-gated/comparison.json) · [Legacy model identities and measurements](legacy-copy-flux.md)

## How much does extracellular mapping change the proposal count?

The placement replay used the November 30 corrected reference's GPR-resolved parent, gene rules, compartment registry and frozen location evidence. The baseline reproduced the archived location rules and used the current planner with native metabolite pool reuse. Two alternative runs assigned the extracellular compartment to genes selected from rejected GO:0005576 records, then recomputed gene-rule locations and expansion proposals with the same planner. The narrower run selected records explicitly mentioning extracellular space. The broader run accepted all rejected records for that term, including “Secreted” alone. [Mapping diagnosis and frozen inputs](../manuscript/draft-v2-review.md#why-the-current-build-has-fewer-copies-and-fewer-flux-capable-copies)

| Placement rule | Genes newly assigned extracellular | Extracellular copies proposed | Total copies proposed before energy screening |
|---|---:|---:|---:|
| Current configuration | 0 | 0 | 2,111 |
| Accept explicit extracellular-space evidence | 16 | 34 | 2,145 |
| Accept all rejected extracellular-region records | 168 | 285 | 2,396 |

Explicit evidence adds **34 proposals**. Even the broader interpretation closes only **285 of the 2,956-copy gap (9.6%)** between the current proposal count and the legacy addition count. Neither alternative underwent energy screening or flux testing. Their retained and flux-capable counts remain unknown.

## What the validity checks establish

- **Legacy equation redundancy.** Of the 5,067 added IDs, 116 reproduce a β1 equation with the compartments retained. All 116 can carry flux. They add no distinct compartment-specific equation, although their gene rules could carry additional information. [Legacy equation audit](legacy-copy-flux.md)
- **Legacy localization uncertainty.** For 824 of 1,194 cytosolic copies and 635 of 945 extracellular copies, current frozen evidence places the known genes only elsewhere. These 1,459 placements warrant review. Incomplete annotations and the unavailable original 2023 placement code limit conclusions about individual enzymes. [Placement evidence and historical code provenance](legacy-placement-rules.md)
- **Current energy artifact.** In the ungated pool-reuse experiment, the ER copy of MAR08357 and 23 inherited reactions sustained ATP dissipation with exchanges closed. The current gate removed seven copies participating in energy-cycle solutions. The retained model showed no positive dissipation for the tested targets before gapfill. Participation in a cycle demonstrates a problem with the modeled combination of reactions and bounds. It does not independently establish a localization error for each enzyme. [ATP witness](../manuscript/draft-v2-results/pool-reuse/README.md) · [Gate decisions](../manuscript/draft-v2-results/pool-reuse-gated/expansion-energy-gate.json)
- **Current structural checks.** All 2,104 retained copies have a gene rule, derive from a single-compartment parent and balance elements using the recorded metabolite formulas. The check used COBRApy on the saved pre-gapfill β2 model. Biological localization requires separate evidence, and blocked flux alone cannot establish that a placement is wrong. [Model examined](../../runs/draft-v2-pool-reuse-gated/beta2.json)

The 34 additional proposals supported by explicit extracellular-space annotations form a focused cohort for review. The evidence supports neither a biological invalidity rate for either build nor a claim that matching the legacy count would improve the reconstruction.
