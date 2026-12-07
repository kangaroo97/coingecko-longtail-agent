#!/usr/bin/env python3
"""Check published evidence files against EVIDENCE-MANIFEST.json.

Recomputes the SHA-256 of every file listed in the manifest and exits
nonzero with a clear error naming the changed file if any hash differs
or any listed file is missing. Reads only; never writes anything.

Usage:
    python3 repo/scripts/check-evidence-manifest.py [--repo DIR] [--manifest FILE]

Defaults: --repo is the repo root (parent of this script's directory),
--manifest is <repo>/EVIDENCE-MANIFEST.json.
"""
import argparse
import hashlib
import json
import os
import sys


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=None,
                        help="repo root (default: parent of scripts/)")
    parser.add_argument("--manifest", default=None,
                        help="manifest path (default: <repo>/EVIDENCE-MANIFEST.json)")
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    repo = args.repo or os.path.dirname(script_dir)
    manifest_path = args.manifest or os.path.join(repo, "EVIDENCE-MANIFEST.json")

    if not os.path.isfile(manifest_path):
        print(f"EVIDENCE CHECK FAILED: manifest not found: {manifest_path}")
        return 1
    with open(manifest_path, encoding="utf-8") as handle:
        manifest = json.load(handle)

    entries = manifest.get("files", [])
    problems = []
    checked = 0
    for entry in entries:
        rel = entry["path"]
        want = entry["sha256"]
        full = os.path.join(repo, rel)
        if not os.path.isfile(full):
            problems.append(f"MISSING: {rel} (listed in manifest, file not found)")
            continue
        got = sha256_file(full)
        checked += 1
        if got != want:
            problems.append(
                f"CHANGED: {rel}\n"
                f"  manifest sha256: {want}\n"
                f"  current  sha256: {got}"
            )

    if problems:
        print("EVIDENCE CHECK FAILED: "
              f"{len(problems)} problem(s) in {len(entries)} listed files "
              f"({checked} hashes recomputed).")
        for problem in problems:
            print(problem)
        print("Do NOT push. Investigate the listed file(s) before proceeding.")
        return 1

    print(f"EVIDENCE CHECK PASSED: {checked} files match EVIDENCE-MANIFEST.json.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
