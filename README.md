# PowerShell Dataset Builder

A toolkit for building high-quality PowerShell instruction-response datasets for fine-tuning LLMs. This project combines automated scraping of official documentation with LLM-based synthetic data generation and dataset merging/cleaning.

## Project Structure

- `main.go`: The core extraction engine that parses PowerShell Markdown documentation.
- `augment/`: Go package for data augmentation (paraphrasing instructions, etc.).
- `cmd/`: Command-line flag handling and file discovery.
- `extractor/`: Logic for extracting instruction-response pairs from parsed Markdown.
- `parser/`: Markdown parsing implementation.
- `output/`: JSONL output handling.
- `scripts/`: Python utilities for dataset management.
    - `generate_synthetic.py`: Generates synthetic PowerShell pairs using Gemini API.
    - `merge_datasets.py`: Merges multiple datasets with quality filtering and deduplication.
- `validat.py`: Dataset statistics and validation utility.

## Prerequisites

### Go Scraper
- Go 1.21+

### Python Scripts
- Python 3.8+
- Dependencies: `pip install -r requirements.txt`

## Getting Started

### 1. Extract from Documentation
Clone the [PowerShell-Docs](https://github.com/MicrosoftDocs/PowerShell-Docs) repository (or provide your own markdown sources) and run the scraper:

```bash
go run main.go --source ./PowerShell-Docs --output ./data/extracted.jsonl
```

### 2. Generate Synthetic Data (Optional)
Configure your Gemini API key in `scripts/.env`:

```bash
python scripts/generate_synthetic.py --pairs 1000 --output ./data/synthetic.jsonl
```

### 3. Merge and Clean
Combine extracted and synthetic data into a final training set (e.g., `data/powershell_merged.jsonl`):

```bash
python scripts/merge_datasets.py --docs ./data/extracted.jsonl --synthetic ./data/synthetic.jsonl --output ./data/powershell_merged.jsonl
```

## Environment Variables

The Python scripts use a `.env` file in the `scripts/` directory. See `scripts/.env.example` for the required keys.

## License

This project is licensed under the MIT License - see the LICENSE file for details.
