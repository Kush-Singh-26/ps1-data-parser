#!/usr/bin/env python3
import argparse
import json
import os
import re
import sys
import time
import logging
import requests
from tqdm import tqdm
from dotenv import load_dotenv

# --- Logging Configuration ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.FileHandler("generation.log"), logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

load_dotenv()

# Topic categories
TOPICS = [
    {"name": "file_management", "description": "Finding, copying, moving, deleting files; recursive searches"},
    {"name": "process_management", "description": "Getting processes, filtering by memory/CPU, killing processes"},
    {"name": "service_management", "description": "Starting, stopping, restarting services; getting status"},
    {"name": "network_diagnostics", "description": "Testing connectivity, DNS lookups, checking open ports"},
    {"name": "user_management", "description": "Listing local users, checking group membership, creating users"},
    {"name": "log_analysis", "description": "Querying Windows Event Logs, filtering by level/source/time"},
    {"name": "csv_json_processing", "description": "Importing/exporting CSV, converting JSON, filtering rows"},
    {"name": "string_manipulation", "description": "String replacement, regex matching, splitting, joining"},
    {"name": "web_requests", "description": "Downloading files, making REST API calls, parsing HTML"},
    {"name": "registry_operations", "description": "Reading/writing registry keys, checking if keys exist"},
    {"name": "scheduled_tasks", "description": "Creating, listing, enabling, disabling scheduled tasks"},
    {"name": "disk_management", "description": "Checking disk space, listing drives, partition info"},
    {"name": "module_management", "description": "Installing, updating, importing, listing PowerShell modules"},
    {"name": "security_permissions", "description": "Getting/setting ACLs, checking file permissions"},
    {"name": "remote_execution", "description": "Invoke-Command, managing PS sessions, parallel commands"},
    {"name": "error_handling", "description": "Try-catch blocks, error variables, logging errors"},
    {"name": "data_export", "description": "Exporting data to HTML, CSV, JSON, XML"},
    {"name": "automation", "description": "Monitoring folders, watching for changes, FileSystemWatcher"},
    {"name": "backup_operations", "description": "Creating timestamped backups, compressing archives"},
    {"name": "configuration_management", "description": "Parsing config files, reading environment variables"},
]

PROMPT_TEMPLATE = """Generate exactly {batch_size} PowerShell instruction-response pairs for: {topic_description}.
Output ONLY a JSON array of objects with keys "instruction" and "response". No markdown, no explanation."""



def call_gemini(api_key: str, model: str, prompt: str) -> str:
    url = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": model, 
        "messages": [{"role": "user", "content": prompt}], 
        "temperature": 0.7,
        "response_format": { "type": "json_object" } 
    }
    response = requests.post(url, headers=headers, json=payload, timeout=90)
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]

def repair_json(content: str) -> str:
    """
    Scans the AI response and manually escapes backslashes that are not 
    part of a valid JSON escape sequence.
    """
    content = re.sub(r"```json|```", "", content).strip()
    
    fixed = ""
    i = 0
    while i < len(content):
        if content[i] == '\\':
            # Check if this is a valid JSON escape sequence
            # (Valid: \", \\, \/, \b, \f, \n, \r, \t, \uXXXX)
            is_valid = False
            if i + 1 < len(content):
                next_char = content[i+1]
                if next_char in ['"', '\\', '/', 'b', 'f', 'n', 'r', 't']:
                    is_valid = True
                elif next_char == 'u' and i + 5 < len(content):
                    # Check for \uXXXX hex sequence
                    if all(c in '0123456789abcdefABCDEF' for c in content[i+2:i+6]):
                        is_valid = True
            
            if is_valid:
                fixed += content[i:i+2] if content[i+1] != 'u' else content[i:i+6]
                i += 2 if content[i+1] != 'u' else 6
            else:
                # It's a lonely backslash (likely a Windows path), escape it!
                fixed += '\\\\'
                i += 1
        else:
            fixed += content[i]
            i += 1
    return fixed

def generate_pairs(api_key: str, model: str, total_pairs: int, output_path: str, batch_size: int):
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    
    existing_count = 0
    if os.path.exists(output_path):
        with open(output_path, "r", encoding="utf-8") as f:
            existing_count = sum(1 for _ in f)
    
    pbar = tqdm(total=total_pairs, initial=existing_count, desc="Generating pairs", unit="pair")
    total_generated = existing_count
    backoff_time = 30 

    with open(output_path, "a", encoding="utf-8") as f:
        for topic in TOPICS:
            if total_generated >= total_pairs: break
            
            topic_target = total_pairs // len(TOPICS)
            topic_count = 0 
            topic_index = TOPICS.index(topic)
            
            # Skip topics already completed
            if existing_count > (topic_index + 1) * topic_target:
                continue

            while topic_count < topic_target and total_generated < total_pairs:
                try:
                    content = call_gemini(api_key, model, PROMPT_TEMPLATE.format(batch_size=batch_size, topic_description=topic['description']))
                    clean_content = repair_json(content)
                    
                    try:
                        data = json.loads(clean_content)
                    except json.JSONDecodeError as je:
                        # Log the problematic content for debugging
                        logger.error(f"JSON Parse Failed. Character causing error: {je}")
                        logger.error(f"Problematic content: {clean_content[:200]}...")
                        time.sleep(5)
                        continue # Try again with a new request

                    # Extract pairs from list or dict
                    pairs = data if isinstance(data, list) else next(iter(data.values())) if isinstance(data, dict) else []

                    for pair in pairs:
                        if total_generated < total_pairs:
                            f.write(json.dumps(pair) + "\n")
                            total_generated += 1
                            topic_count += 1
                            pbar.update(1)
                    
                    f.flush()
                    backoff_time = 30 
                    time.sleep(5)
                    
                except requests.exceptions.HTTPError as e:
                    status = e.response.status_code
                    if status in [429, 503, 502, 504]:
                        logger.warning(f"API busy ({status}). Waiting {backoff_time}s...")
                        time.sleep(backoff_time)
                        backoff_time = min(backoff_time * 2, 300)
                    else:
                        logger.error(f"HTTP Error {status}: {e}")
                        time.sleep(30)
                except Exception as e:
                    logger.error(f"Error: {e}")
                    time.sleep(20)
    
    pbar.close()
    logger.info(f"Finished! Final count: {total_generated}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="gemini-2.5-flash")
    parser.add_argument("--pairs", type=int, default=5000)
    parser.add_argument("--batch-size", type=int, default=2)
    parser.add_argument("--output", default="my_data.jsonl")
    args = parser.parse_args()

    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        print("Error: GOOGLE_API_KEY not found in .env")
        sys.exit(1)

    generate_pairs(api_key, args.model, args.pairs, args.output, args.batch_size)

if __name__ == "__main__":
    main()