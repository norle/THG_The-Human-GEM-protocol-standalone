"""Prepare GTEx v10 lung read counts for the standalone GIMME workflow."""

import argparse
import csv
import json
from pathlib import Path

import pandas as pd

from thg_protocol.runtime.hashing import sha256_file


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gct", type=Path)
    parser.add_argument("reference", type=Path, help="THG reference JSON")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    model = json.loads(args.reference.read_text())
    genes = {gene["id"] for gene in model["genes"]}
    with args.gct.open() as stream:
        if stream.readline().strip() != "#1.2":
            raise ValueError("expected GCT 1.2")
        expected_rows, expected_samples = map(int, stream.readline().split())
        columns = stream.readline().rstrip("\n").split("\t")
        if columns[:2] != ["Name", "Description"]:
            raise ValueError("unexpected GCT headers")
    samples = columns[2:]
    counts = pd.read_csv(args.gct, sep="\t", skiprows=2).set_index("Name")
    counts = counts.drop(columns="Description")
    if (
        counts.shape != (expected_rows, expected_samples)
        or list(counts.columns) != samples
        or not counts.index.is_unique
        or counts.isna().any().any()
        or (counts < 0).any().any()
    ):
        raise ValueError("unexpected dimensions, duplicate input IDs or invalid counts")
    depth = counts.sum()
    if (depth <= 0).any():
        raise ValueError("sample with no reads")
    counts.index = counts.index.str.replace(r"\.\d+(?=_PAR_Y$|$)", "", regex=True)
    duplicates = counts.index[counts.index.duplicated(keep=False)].unique().tolist()
    if set(duplicates) & genes:
        raise ValueError("colliding version-stripped IDs in the reference")
    mapped = counts.loc[counts.index.isin(genes)].divide(depth, axis=1) * 1_000_000
    args.output.mkdir(parents=True, exist_ok=False)
    for name, selected in (("expression", samples), ("pilot", samples[:3])):
        with (args.output / f"{name}.csv").open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["sample_id", "gene_id", "value", "units"])
            for sample in selected:
                writer.writerows(
                    (sample, gene, value, "CPM")
                    for gene, value in mapped[sample].items()
                )
    (args.output / "mapping-summary.json").write_text(
        json.dumps(
            {
                "release": "GTEx v10 RNA-SeQC gene reads, bulk lung",
                "input_sha256": sha256_file(args.gct),
                "reference_sha256": sha256_file(args.reference),
                "namespace": "Ensembl stable gene ID",
                "normalization": "reads per million total reads across all GCT rows",
                "gene_rows": expected_rows,
                "samples": samples,
                "library_sizes": depth.to_dict(),
                "duplicate_stable_ids": duplicates,
                "mapped_genes": len(mapped),
                "unmapped_input_rows": expected_rows - len(mapped),
                "unmapped_reference_genes": sorted(genes - set(mapped.index)),
                "measured_zeros": int((mapped == 0).to_numpy().sum()),
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
