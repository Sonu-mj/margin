#!/usr/bin/env python3
"""Stream a bounded slice of the Copilot Coding Agent traces (CC-BY).

The full release is ~3 GB across 7 daily tar.gz archives. This script
streams one archive, extracts one inner shard, and stops after N
sessions, so only a few MB cross the network.

Usage: python3 scripts/fetch_copilot_sample.py [date] [shard] [n] [out]
Defaults reproduce data/copilot_sessions_derived.jsonl's source slice:
2026-06-06, shard-0000, first 300 sessions (convenience slice, not random).
Attribution: Microsoft Azure / GitHub Copilot Coding Agent Traces 2026,
Azure/AzurePublicDataset, CC-BY. Keep this attribution with any reuse.
"""
import gzip
import json
import sys
import tarfile
import urllib.request

sys.path.insert(0, ".")
from margin_core import ingest  # noqa: E402

BASE = ("https://github.com/Azure/AzurePublicDataset/releases/download/"
        "ghcp-coding-agent-2026/date.{date}.tar.gz")


def main(date="2026-06-06", shard="shard-0000", n=300,
         out="data/copilot_sessions_derived.jsonl"):
    url = BASE.format(date=date)
    member = f"date={date}/{shard}.jsonl.gz"
    sessions = []
    with urllib.request.urlopen(url) as resp:  # noqa: S310 (fixed GitHub URL)
        with tarfile.open(fileobj=resp, mode="r|gz") as tar:
            for entry in tar:
                if entry.name != member:
                    continue
                raw = tar.extractfile(entry)
                with gzip.GzipFile(fileobj=raw) as gz:
                    for line in gz:
                        sessions.append(ingest.validate_session(
                            json.loads(line)))
                        if len(sessions) >= n:
                            break
                break
    if not sessions:
        raise SystemExit(f"member {member} not found in {url}")
    with open(out, "w", encoding="utf-8") as fh:
        for s in sessions:
            fh.write(json.dumps(ingest.session_aggregate(s)) + "\n")
    print(json.dumps(ingest.summarise(sessions), indent=1))
    print(f"wrote {len(sessions)} derived sessions to {out}")


if __name__ == "__main__":
    main(*sys.argv[1:4], **({"out": sys.argv[4]} if len(sys.argv) > 4 else {}))
