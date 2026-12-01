"""Measure matched KEGG reaction lookups using an archived harvest as the frame."""

import argparse
import ast
import hashlib
import json
import random
import re
import time
import traceback
from pathlib import Path

import requests

from thg_protocol.services.kegg import KeggClient

ID = r"[CG]\d{5}"
LEGACY_URL = "https://www.kegg.jp/dbget-bin/www_bget?rn:"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("legacy", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--failure-backoff", type=float, default=20.0)
    args = parser.parse_args()
    if not 0 <= args.failure_backoff <= 20:
        parser.error("--failure-backoff must be between 0 and 20 seconds")
    archived = args.legacy / "models/Human_Database_251022.xml"
    xml = archived.read_text()
    strata = {"compound": set(), "glycan": set()}
    for reaction in re.findall(r"<reaction\s.*?</reaction>", xml, re.S):
        group = "glycan" if re.search(r'species="M_G\d{5}', reaction) else "compound"
        strata[group].update(re.findall(r"kegg\.reaction/(R\d{5})", reaction))
    strata["compound"] -= strata["glycan"]
    rng = random.Random(20261130)
    selected = {
        group: rng.sample(sorted(ids), size)
        for (group, ids), size in zip(strata.items(), (16, 4), strict=True)
    }
    batches = [
        selected["compound"][start : start + 8] + selected["glycan"][2 * i : 2 * i + 2]
        for i, start in enumerate((0, 8))
    ]
    source = args.legacy / "functions/function_bm_gdb.py"
    legacy_module = ast.parse(source.read_text())
    code = next(
        node
        for node in legacy_module.body
        if isinstance(node, ast.FunctionDef) and node.name == "getReacParam"
    )
    observations = []
    cache = {}
    started = time.monotonic()
    budget = 510 if args.failure_backoff else 120
    request_budget = 90

    def lookup(url, *, backoff=0):
        url = url.replace("http://", "https://", 1)
        if state == "cold" and (
            sum(row["cache"] == "cold" for row in observations) >= request_budget
            or time.monotonic() - started >= budget
        ):
            return b""
        origin = time.monotonic()
        row = {"batch": batch_id, "path": path, "cache": state, "url": url}
        observations.append(row)
        try:
            if state == "warm":
                cached = cache.get((path, url))
                row["cache_hit"] = cached is not None
                return cached or b""
            response = requests.get(url, timeout=min(6, budget - (origin - started)))
            row.update(
                status=response.status_code,
                bytes=len(response.content),
                response_seconds=time.monotonic() - origin,
            )
            response.raise_for_status()
            cache[(path, url)] = response.content
            return response.content
        except requests.RequestException as error:
            row["failure"] = type(error).__name__
            wait = min(
                backoff,
                args.failure_backoff,
                max(0, budget - (time.monotonic() - started)),
            )
            if state == "cold":
                time.sleep(wait)
                row["backoff_seconds"] = wait
            return b""
        finally:
            row["elapsed_seconds"] = time.monotonic() - origin

    namespace = {
        "re": re,
        "traceback": traceback,
        "print": lambda *args: None,
        "getHtml": lambda url, seconds: lookup(url, backoff=float(seconds)),
    }
    exec(
        compile(ast.Module(body=[code], type_ignores=[]), str(source), "exec"),
        namespace,
    )

    def legacy_records(ids):
        records = {}
        for identifier in ids:
            begin = time.monotonic()
            first = len(observations)
            page = lookup(LEGACY_URL + identifier, backoff=20)
            parsed = namespace["getReacParam"](page, 20) if page else None
            if parsed:
                records[identifier] = {
                    "substrates": sorted({item[2] for item in parsed[1]}),
                    "products": sorted({item[2] for item in parsed[2]}),
                    "ec": sorted({item[1] for item in parsed[4] if item[1]}),
                }
            units.append(
                {
                    "id": identifier,
                    "elapsed_seconds": time.monotonic() - begin,
                    "requests": len(observations) - first,
                    "complete": identifier in records,
                }
            )
        return records

    class MeasuredKegg(KeggClient):
        def _get(self, url):
            return lookup(url).decode()

    def modern_records(ids):
        records = {}
        for identifier, entry in MeasuredKegg().get_reaction_entries(ids).items():
            equation = re.search(r"^EQUATION\s+(.+)$", entry, re.M)
            if not equation or "<=>" not in equation[1]:
                continue
            lhs, rhs = equation[1].split("<=>", 1)
            enzymes = re.search(r"^ENZYME\s+(.+)$", entry, re.M)
            records[identifier] = {
                "substrates": sorted(set(re.findall(ID, lhs))),
                "products": sorted(set(re.findall(ID, rhs))),
                "ec": sorted(enzymes[1].split()) if enzymes else [],
            }
        return records

    runs = []
    for batch_id, ids in enumerate(batches):
        for state in ("cold", "warm"):
            for path in ("html", "rest") if batch_id == 0 else ("rest", "html"):
                units = []
                first = len(observations)
                begin = time.monotonic()
                records = (legacy_records if path == "html" else modern_records)(ids)
                elapsed = time.monotonic() - begin
                requests_elapsed = sum(
                    row["elapsed_seconds"] for row in observations[first:]
                )
                runs.append(
                    {
                        "batch": batch_id,
                        "path": path,
                        "cache": state,
                        "requested": ids,
                        "records": records,
                        "units": units,
                        "elapsed_seconds": elapsed,
                        "parse_seconds": max(0, elapsed - requests_elapsed),
                        "budget_reached": state == "cold"
                        and (
                            elapsed + begin - started >= budget
                            or sum(row["cache"] == "cold" for row in observations)
                            >= request_budget
                        ),
                    }
                )
    assert all(len(batch) == 10 for batch in batches)
    args.output.write_text(
        json.dumps(
            {
                "frame_sha256": hashlib.file_digest(
                    archived.open("rb"), "sha256"
                ).hexdigest(),
                "legacy_parser_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "population": {key: len(ids) for key, ids in strata.items()},
                "selected": selected,
                "time_budget_seconds": budget,
                "max_legacy_failure_backoff_seconds": args.failure_backoff,
                "request_budget": request_budget,
                "requests": observations,
                "runs": runs,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main()
