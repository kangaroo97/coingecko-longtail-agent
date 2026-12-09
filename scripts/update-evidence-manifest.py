#!/usr/bin/env python3
"""Extend EVIDENCE-MANIFEST.json with any published cohort receipt not yet listed.

Usage: python3 scripts/update-evidence-manifest.py [--repo <path>]

- Scans <repo> for cohort-YYYY-MM-DD-receipt.json files (repo root only)
  and for receipts/resolution-agg-YYYY-MM-DD.json files.
- Adds missing entries (path + sha256, sorted by path) to EVIDENCE-MANIFEST.json.
- Never removes or changes existing entries; never touches any other file.
- The manifest never lists itself. Exits 0 when nothing was missing.
- Run BEFORE the manifest check in a cohort job, so the new receipt is
  protected by the gate from the moment it is pushed.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    args = ap.parse_args()
    repo = Path(args.repo)
    manifest_path = repo / "EVIDENCE-MANIFEST.json"
    if not manifest_path.is_file():
        print("EVIDENCE-MANIFEST.json not found in repo; refusing to create it here.",
              file=sys.stderr)
        return 1
    manifest = json.loads(manifest_path.read_text())
    listed = {entry["path"] for entry in manifest.get("files", [])}
    added = []
    for receipt in sorted(repo.glob("cohort-????-??-??-receipt.json")):
        rel = receipt.name
        if rel in listed:
            continue
        added.append({"path": rel, "sha256": sha256_file(receipt)})
    for agg in sorted((repo / "receipts").glob("resolution-agg-????-??-??.json")):
        rel = f"receipts/{agg.name}"
        if rel in listed:
            continue
        added.append({"path": rel, "sha256": sha256_file(agg)})
    if not added:
        print(f"MANIFEST UP TO DATE: {len(listed)} files listed; "
              "no new cohort receipt to add.")
        return 0
    manifest["files"].extend(added)
    manifest["files"].sort(key=lambda e: e["path"])
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    for entry in added:
        print(f"ADDED: {entry['path']} {entry['sha256']}")
    print(f"MANIFEST UPDATED: {len(added)} file(s) added, "
          f"{len(manifest['files'])} total.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
