# Literature check (spec L1), 2026-12-11

Three web searches (2026-12-11). They were short, not a systematic review, so
the conclusions below are worded as "found nothing", not "nothing exists".

## 1. Per-sample context-specific models and their consensus rules

Query: per-sample context-specific GEMs, consensus by union or frequency
threshold, GTEx individual samples.

- Gustafsson et al., ftINIT (PNAS 2023, doi:10.1073/pnas.2217868120;
  bioRxiv 10.1101/2022.04.25.489379). GTEx tissue models built from the
  median expression per tissue; a structural comparison used 8 samples per
  tissue. No union consensus over per-sample models.
- Genetically personalised flux models from GTEx-trained expression (Nature
  Communications 2022, doi:10.1038/s41467-022-35017-7). Individual-level
  models, no consensus model across samples.
- Not found: a published method that reduces a reference per sample and
  keeps the union of the reactions active in any sample.

**Consequence for R6:** do not call per-sample reduction new (it is in the
group thesis, and per-individual models exist). The union consensus may be
called "not found in the work we checked", not "new".

## 2. GEMs with a glycocalyx compartment

- McGarrity et al., iEC2812 (Sci Rep 2018, doi:10.1038/s41598-018-25015-5):
  an endothelial reconstruction on RECON1 that links glycan metabolism to
  glycocalyx shedding after LPS stimulation. It has no glycocalyx compartment.
- Related review: Frontiers in Cardiovascular Medicine 2016,
  doi:10.3389/fcvm.2016.00010.
- Not found: a GEM with a glycocalyx compartment. iEC2812 stays the closest
  work.

## 3. Energy-generating cycles outside the cytosol

- Fritzemeier et al. 2017 (PLoS Comput Biol 13:e1005494,
  doi:10.1371/journal.pcbi.1005494): EGCs in 238 of 350 models, about 25%
  biomass inflation, and a detection and removal method. Detection drains
  cytosolic carriers.
- Noor, st-FBA (arXiv:1803.04999): removes internal and unrealistic energy
  cycles; notes that energy exchange between compartments matters.
- MitoMAMMAL (bioRxiv 2024, doi:10.1101/2024.07.26.605281): a mitochondrial
  model; the parts we read do not report a compartment-resolved EGC check.
- Not found: a published compartment-by-compartment EGC assay, or a report of
  an ER energy cycle in Human-GEM.

Sources: https://www.pnas.org/doi/10.1073/pnas.2217868120 ,
https://www.biorxiv.org/content/10.1101/2022.04.25.489379v1.full ,
https://d-nb.info/1280591811/34 ,
https://www.nature.com/articles/s41598-018-25015-5 ,
https://www.frontiersin.org/journals/cardiovascular-medicine/articles/10.3389/fcvm.2016.00010/full ,
https://doi.org/10.1371/JOURNAL.PCBI.1005494 ,
https://ar5iv.labs.arxiv.org/html/1803.04999 ,
https://www.biorxiv.org/content/10.1101/2024.07.26.605281.full.pdf
