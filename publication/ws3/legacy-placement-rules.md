# Where the legacy compartment copies came from

The 2023 β2 archive added 5,067 compartment copies. The standalone reference proposes 2,140, and they sit in different compartments. This note records what could be traced about the difference and what could not.

## Legacy copies sit mostly in the cytosol and extracellular space

| Compartment | Legacy copies | Flux-capable | Standalone copies |
|---|---:|---:|---:|
| Cytosol (`c`) | 1,194 | 827 (69%) | 73 |
| Extracellular (`e`) | 945 | 416 (44%) | 0 |
| Nucleus (`n`) | 930 | 149 (16%) | 285 |
| Endoplasmic reticulum (`r`) | 591 | 170 (29%) | 300 |
| Mitochondria (`m`) | 569 | 238 (42%) | 230 |
| Golgi (`g`) | 379 | 35 (9%) | 129 |
| Peroxisome (`x`) | 363 | 173 (48%) | 88 |
| Lysosome (`l`) | 96 | 21 (22%) | 79 |

The legacy cytosolic and extracellular copies account for 1,243 of its 2,029 flux-capable copies (61%). The standalone reference also places copies in the cell membrane (427), vesicle (206), inner mitochondria (171), cytoskeleton (111) and cilium (41), which the legacy archive has none of. [Measurements](legacy-placement.json) · [Script](../scripts/measure_legacy_placement.py)

## Most of those copies lack support in the current evidence

Each legacy copy was compared with the frozen gene locations of the corrected reference run.

- **Extracellular, 945 copies.** For 213, a gene has UniProt "Secreted" evidence that the current rules reject. For 635, the genes have only other locations. For 82, no location resolves, and 15 genes are not in the current reference.
- **Cytosol, 1,194 copies.** For 326, a gene has cytosol evidence. For 824, the genes are located only elsewhere. For 43, no location resolves, and one gene is not in the current reference.

The current evidence does not support most legacy cytosolic and extracellular placements. That is a statement about the current evidence sources, GOA and UniProt through the GO graph, not a verdict on each placement.

## The legacy placement code matches this pattern

The legacy repository's location code (`functions/gpr/get_location_def.py`, commit `c773f57`, March 2025) maps UniProt location text with substring tests:

- Any text containing `xtracel` becomes extracellular, so "extracellular exosome" and "extracellular vesicle" qualify.
- Text containing `ytosol`, `ytoplasm` or `ntracel` becomes cytosol. So does text that is not recognised at all, or that contains a period or newline.
- Text containing `enter`, `entro`, `RNA`, `DNA` or `axon` becomes nucleus, and `ndosom` becomes endoplasmic reticulum.

The standalone rules instead walk the GO graph from each annotation to a configured compartment and reject a term that has no configured ancestor.

**Limit of this comparison.** The 2023 archive comes from commit `fad16c2`, which does not contain this file, and the code that built it was not recovered. The rules above show how the later legacy code behaves and agree with the pattern in the archive. They do not prove the archive was built with them.

## One rule in the standalone pipeline is worth changing

UniProt "Secreted" resolves to GO:0005576 (extracellular region). The modeled extracellular compartment is GO:0005615 (extracellular space), a part of that region. The resolver walks upward only, so it never reaches the configured term and rejects 683 evidence records as `location-not-in-registry`. Adding `"GO:0005576": "e"` to `beta2.compartment_go_aliases`, the mechanism already used for `GO:0005737`, would place genuinely secreted enzymes in the extracellular space. This is not enabled in the reference configuration, so no reported number depends on it.
