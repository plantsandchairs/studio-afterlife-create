#!/usr/bin/env python3
"""Fine-tune a local LLM on the good training dataset."""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GOOD_DATA = ROOT / "training-good-export.jsonl"
OLLAMA_MODelfile = ROOT / "Modelfile"
TRAINING_JSON = ROOT / "training-data.json"


def convert_to_training_format():
    """Convert JSONL entries to instruction/response pairs for fine-tuning."""
    entries = []
    with open(GOOD_DATA, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            entry = json.loads(line)

            # Build instruction from agent + project + input
            instruction = f"You are the {entry['agent'].replace('_', ' ').title()} for Plants and Chairs Design Studio.\n\n"
            instruction += f"Project: {entry['project']}\n"
            instruction += f"Input: {entry['input_preview']}\n\n"
            instruction += "Produce your best output:"

            response = entry["output"]

            entries.append({
                "instruction": instruction,
                "input": "",
                "output": response,
                "agent": entry["agent"],
                "rating": entry.get("rating"),
                "feedback_text": entry.get("feedback_text"),
            })

    with open(TRAINING_JSON, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2)

    print(f"Converted {len(entries)} entries to training format")
    print(f"Saved to: {TRAINING_JSON}")
    return entries


def create_modelfile(base_model: str = "llama3.2"):
    """Create an Ollama Modelfile for the fine-tuned model."""
    modelfile_content = f'''FROM {base_model}

SYSTEM """You are the Design Pipeline Agent for Plants and Chairs Design Studio. You have been fine-tuned on high-quality examples of design work, client communication, and studio operations. You write in Eric's tone: direct, professional, calm, actionable, short, confident. No fluff, no cheesy lines, no long em dashes. You always reference specific project details and never write generic template text."""

# Training examples embedded as context
'''

    # Read training data and add as examples
    with open(TRAINING_JSON, "r", encoding="utf-8") as f:
        entries = json.load(f)

    for i, entry in enumerate(entries[:10]):  # Embed top 10 examples
        modelfile_content += f"""
MESSAGE user {entry['instruction']}
MESSAGE assistant {entry['output']}
"""

    modelfile_content += f"""
PARAMETER temperature 0.7
PARAMETER top_p 0.9
PARAMETER stop "</s>"
"""

    OLLAMA_MODelfile.write_text(modelfile_content, encoding="utf-8")
    print(f"Created Modelfile at: {OLLAMA_MODelfile}")


def check_ollama():
    """Check if Ollama is installed."""
    try:
        result = subprocess.run(["ollama", "--version"], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            print(f"Ollama found: {result.stdout.strip()}")
            return True
    except FileNotFoundError:
        pass
    print("Ollama not found. Install: brew install ollama")
    return False


def list_models():
    """List available Ollama models."""
    try:
        result = subprocess.run(["ollama", "list"], capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            print("Available models:")
            print(result.stdout)
        else:
            print("No models found. Pull one with: ollama pull llama3.2")
    except Exception as e:
        print(f"Error listing models: {e}")


def create_model(model_name: str = "studio-create"):
    """Create the Ollama model from Modelfile."""
    print(f"\nCreating Ollama model: {model_name}")
    print("Run this command:")
    print(f"  ollama create {model_name} -f {OLLAMA_MODelfile}")
    print(f"\nThen test it:")
    print(f"  ollama run {model_name}")


def generate_dataset_stats():
    """Generate statistics about the training dataset."""
    entries = []
    with open(GOOD_DATA, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            entries.append(json.loads(line))

    agents = {}
    ratings = []
    total_chars = 0

    for entry in entries:
        agent = entry["agent"]
        agents[agent] = agents.get(agent, 0) + 1
        ratings.append(entry.get("rating", 0))
        total_chars += len(entry.get("output", ""))

    print("\n=== Training Dataset Stats ===")
    print(f"Total examples: {len(entries)}")
    print(f"Average rating: {sum(ratings)/len(ratings):.1f}★")
    print(f"Total output chars: {total_chars:,}")
    print(f"Average output length: {total_chars//len(entries):,} chars")
    print("\nBy agent:")
    for agent, count in sorted(agents.items(), key=lambda x: -x[1]):
        print(f"  {agent}: {count} examples")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Fine-tune local LLM on studio data")
    parser.add_argument("--convert", action="store_true", help="Convert dataset to training format")
    parser.add_argument("--modelfile", action="store_true", help="Create Ollama Modelfile")
    parser.add_argument("--check", action="store_true", help="Check Ollama installation")
    parser.add_argument("--stats", action="store_true", help="Show dataset statistics")
    parser.add_argument("--all", action="store_true", help="Run all steps")
    parser.add_argument("--model-name", default="studio-create", help="Ollama model name")

    args = parser.parse_args()

    if not any([args.convert, args.modelfile, args.check, args.stats, args.all]):
        print("Usage: python finetune.py --all")
        print("   or: python finetune.py --convert --modelfile --stats")
        return

    if args.all or args.stats:
        generate_dataset_stats()

    if args.all or args.convert:
        convert_to_training_format()

    if args.all or args.modelfile:
        create_modelfile()

    if args.all or args.check:
        if check_ollama():
            list_models()
            if args.all or args.modelfile:
                create_model(args.model_name)
        else:
            print("\nTo install Ollama:")
            print("  brew install ollama")
            print("  ollama pull llama3.2")
            print("\nThen re-run: python finetune.py --all")


if __name__ == "__main__":
    main()
