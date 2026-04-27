import json
from collections import Counter

# Update this path if you named your file differently
file_path = './data/powershell_merged.jsonl'

total_pairs = 0
file_counts = Counter()

print(f"Analyzing {file_path}...\n")

try:
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            # Skip empty lines just in case
            if not line.strip():
                continue
                
            total_pairs += 1
            
            # Parse the JSON to ensure it's valid and extract the 'source'
            try:
                pair = json.loads(line)
                file_counts[pair.get('source', 'unknown')] += 1
            except json.JSONDecodeError:
                print(f"Warning: Invalid JSON found on line {total_pairs}")

    # Print the results
    print("--- Dataset Statistics ---")
    print(f"Total Instruction-Response Pairs : {total_pairs:,}")
    print(f"Total Unique Cmdlets Processed   : {len(file_counts):,}")
    
    print("\nTop 5 Cmdlets by Example Count (including augmentations):")
    for source, count in file_counts.most_common():
        print(f"  - {source}: {count} pairs")

except FileNotFoundError:
    print(f"Error: Could not find the file at {file_path}")
    print("Make sure you ran the Go scraper and the path is correct.")