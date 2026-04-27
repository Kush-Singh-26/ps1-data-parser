#!/usr/bin/env python3
"""
Merge and clean PowerShell training datasets.

Usage:
    python scripts/merge_datasets.py \
        --docs data/powershell_7_5_all.jsonl \
        --synthetic data/synthetic.jsonl \
        --output data/powershell_final.jsonl
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path


def load_jsonl(path: str) -> list:
    """Load a JSONL file into a list of dicts."""
    pairs = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    pairs.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return pairs


def is_clean_pair(pair: dict) -> bool:
    """Check if a training pair meets quality standards."""
    instruction = pair.get("instruction", "").strip()
    response = pair.get("response", "").strip()
    source = pair.get("source", "")

    # Skip empty
    if not instruction or not response:
        return False

    # Skip very short instructions
    if len(instruction) < 15:
        return False

    # Skip instructions that are just single words or fragments
    if len(instruction.split()) < 3:
        return False

    # Skip instructions containing newlines (description bleeding)
    if "\n" in instruction:
        return False

    # Skip responses that are just paths or simple values (not commands)
    if not re.search(r"[A-Za-z]+-[A-Za-z]+", response) and not re.search(
        r"[\$@]", response
    ):
        return False

    # Skip responses containing PowerShell output patterns
    if "PS>" in response or response.strip().startswith("PS "):
        return False

    # Skip responses that look like directory listings
    if re.search(r"Mode\s+LastWriteTime\s+Length\s+Name", response):
        return False

    # Skip responses that are just variable assignments without context
    lines = [l.strip() for l in response.split("\n") if l.strip()]
    if len(lines) == 1 and re.match(r"^\$[a-zA-Z]+\s*$", lines[0]):
        return False

    return True


def filter_about_entries(pairs: list) -> list:
    """Filter about_* entries more aggressively."""
    filtered = []
    for pair in pairs:
        source = pair.get("source", "")

        # Skip all about_* entries
        if source.startswith("about_"):
            continue

        if is_clean_pair(pair):
            filtered.append(pair)

    return filtered


def deduplicate(pairs: list) -> list:
    """Remove duplicate pairs based on instruction similarity."""
    seen = set()
    unique = []

    for pair in pairs:
        # Normalize instruction for dedup
        key = pair["instruction"].lower().strip()
        # Remove extra whitespace
        key = re.sub(r"\s+", " ", key)

        if key not in seen:
            seen.add(key)
            unique.append(pair)

    return unique


def main():
    parser = argparse.ArgumentParser(description="Merge and clean PowerShell datasets")
    parser.add_argument(
        "--docs",
        type=str,
        default="data/powershell_7_5_all.jsonl",
        help="Path to Go scraper output JSONL",
    )
    parser.add_argument(
        "--synthetic",
        type=str,
        default=None,
        help="Path to synthetic data JSONL (optional)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="data/powershell_final.jsonl",
        help="Output merged JSONL path",
    )
    parser.add_argument(
        "--keep-about",
        action="store_true",
        help="Keep about_* entries (not recommended)",
    )
    args = parser.parse_args()

    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)

    # Load doc pairs
    print(f"Loading doc pairs from {args.docs}...")
    doc_pairs = load_jsonl(args.docs)
    print(f"  Loaded {len(doc_pairs)} raw doc pairs")

    # Filter about_* entries
    if args.keep_about:
        doc_pairs = [p for p in doc_pairs if is_clean_pair(p)]
        print(f"  After quality filter: {len(doc_pairs)} pairs")
    else:
        doc_pairs = filter_about_entries(doc_pairs)
        print(
            f"  After filtering out about_* and quality filter: {len(doc_pairs)} pairs"
        )

    # Load synthetic pairs if provided
    synthetic_pairs = []
    if args.synthetic and os.path.exists(args.synthetic):
        print(f"\nLoading synthetic pairs from {args.synthetic}...")
        synthetic_pairs = load_jsonl(args.synthetic)
        synthetic_pairs = [p for p in synthetic_pairs if is_clean_pair(p)]
        print(f"  Loaded {len(synthetic_pairs)} synthetic pairs")

    # Merge
    all_pairs = doc_pairs + synthetic_pairs
    print(f"\nMerged total: {len(all_pairs)} pairs")

    # Deduplicate
    all_pairs = deduplicate(all_pairs)
    print(f"After deduplication: {len(all_pairs)} pairs")

    # Write output
    with open(args.output, "w", encoding="utf-8") as f:
        for pair in all_pairs:
            f.write(json.dumps(pair, ensure_ascii=False) + "\n")

    print(f"\nFinal dataset written to {args.output}")
    print(f"Total pairs: {len(all_pairs)}")

    # Print breakdown by source
    sources = {}
    for pair in all_pairs:
        src = pair.get("source", "unknown")
        sources[src] = sources.get(src, 0) + 1

    print(f"\nBreakdown by source (top 10):")
    for src, count in sorted(sources.items(), key=lambda x: -x[1])[:10]:
        print(f"  {src}: {count}")


if __name__ == "__main__":
    main()
