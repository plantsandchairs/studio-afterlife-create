#!/usr/bin/env python3
"""Studio Create CLI — run design pipeline agents using the Skill System."""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from skill_manager import (
    skills_list,
    skill_view,
    build_skill_invocation_message,
    scan_skill_commands,
    create_skill,
    edit_skill,
    delete_skill,
    _security_scan,
)

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "outputs"
LOG_FILE = ROOT / "training-log.jsonl"


def list_agents():
    print("\nAvailable skills (agents):\n")
    for skill in skills_list():
        cmd = "/" + skill["name"].replace("_", "-")
        print(f"  {cmd:<25}  {skill['description'][:60]}")
    print(f"\n  Run: studio-create <skill-name> --input <file> --project <id>\n")


def read_input(source: str | None) -> str:
    if source is None or source == "-":
        print("Paste input (Ctrl+D when done):\n")
        return sys.stdin.read()
    path = Path(source)
    if path.exists():
        return path.read_text()
    return source


def log_output(skill: str, input_text: str, output_text: str, project: str | None):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "agent": skill,
        "project": project or "general",
        "input_preview": input_text[:500],
        "output": output_text,
        "feedback": None,
        "rating": None,
        "model": os.environ.get("MODEL", "unknown"),
    }
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def save_output(entry: dict):
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    slug = entry["project"].replace(" ", "-").lower()
    filename = f"{ts}_{entry['agent']}_{slug}.md"
    path = OUTPUT_DIR / filename
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# {entry['agent'].replace('_', ' ').title()}\n\n")
        f.write(f"**Project:** {entry['project']}\n")
        f.write(f"**Time:** {entry['timestamp']}\n\n")
        f.write("---\n\n")
        f.write(entry["output"])
    return path


def run_skill(skill_name: str, input_source: str | None, project: str | None):
    skill = skill_view(skill_name)
    if not skill:
        print(f"Skill '{skill_name}' not found.")
        list_agents()
        sys.exit(1)

    user_input = read_input(input_source)

    # Build invocation message
    invocation = build_skill_invocation_message("/" + skill_name.replace("_", "-"), user_input)
    if not invocation:
        print(f"Failed to build invocation for '{skill_name}'")
        sys.exit(1)

    # Add project context
    full_prompt = f"""{invocation}

---

## Project Context
{project or "General studio work"}

## Input
{user_input}

## Output
"""

    print("\n" + "=" * 60)
    print("PROMPT READY — paste this into your LLM:")
    print("=" * 60 + "\n")
    print(full_prompt)
    print("\n" + "=" * 60)

    try:
        import subprocess
        subprocess.run(["pbcopy"], input=full_prompt.encode(), check=False)
        print("(Prompt copied to clipboard)")
    except Exception:
        pass

    print("\nPaste the LLM response above to save it, or press Enter to skip.\n")

    response = sys.stdin.read()
    if response.strip():
        entry = log_output(skill_name, user_input, response, project)
        path = save_output(entry)
        print(f"\nSaved to: {path}")
        print(f"Logged to: {LOG_FILE}")
    else:
        print("No response saved.")


def main():
    parser = argparse.ArgumentParser(description="Studio Create — Skill System CLI")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # run
    run_parser = subparsers.add_parser("run", help="Run a skill")
    run_parser.add_argument("skill", help="Skill name (e.g. intake, social)")
    run_parser.add_argument("--input", "-i", help="Input file or text")
    run_parser.add_argument("--project", "-p", help="Project name or ID")

    # list
    subparsers.add_parser("list", help="List available skills")

    # scan
    scan_parser = subparsers.add_parser("scan", help="Security scan skills")
    scan_parser.add_argument("skill", nargs="?", help="Specific skill to scan")

    # create
    create_parser = subparsers.add_parser("create", help="Create a new skill")
    create_parser.add_argument("name", help="Skill name")
    create_parser.add_argument("--file", "-f", required=True, help="SKILL.md file")

    # edit
    edit_parser = subparsers.add_parser("edit", help="Edit an existing skill")
    edit_parser.add_argument("name", help="Skill name")
    edit_parser.add_argument("--file", "-f", required=True, help="New SKILL.md file")

    # delete
    delete_parser = subparsers.add_parser("delete", help="Delete a skill")
    delete_parser.add_argument("name", help="Skill name")

    # commands
    subparsers.add_parser("commands", help="List slash commands")

    args = parser.parse_args()

    if not args.command:
        list_agents()
        return

    if args.command == "list":
        list_agents()
    elif args.command == "commands":
        for cmd_name, info in scan_skill_commands().items():
            print(f"{cmd_name:<25} {info['description'][:50]}")
    elif args.command == "run":
        run_skill(args.skill, args.input, args.project)
    elif args.command == "scan":
        if args.skill:
            skill_dir = ROOT / "skills" / args.skill
            scan = _security_scan(skill_dir)
            print(f"{args.skill}: {scan['verdict']}")
            for finding in scan["findings"]:
                print(f"  [{finding['severity']}] {finding['message']}")
        else:
            for skill in skills_list():
                skill_dir = ROOT / "skills" / skill["name"]
                scan = _security_scan(skill_dir)
                print(f"{skill['name']}: {scan['verdict']} ({len(scan['findings'])} findings)")
    elif args.command == "create":
        content = Path(args.file).read_text()
        result = create_skill(args.name, content)
        print(json.dumps(result, indent=2))
    elif args.command == "edit":
        content = Path(args.file).read_text()
        result = edit_skill(args.name, content)
        print(json.dumps(result, indent=2))
    elif args.command == "delete":
        result = delete_skill(args.name)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
