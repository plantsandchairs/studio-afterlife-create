#!/usr/bin/env python3
"""Auto-improve skills by patching SKILL.md based on bad feedback patterns."""

import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

SKILLS_ROOT = Path(__file__).resolve().parent / "skills"
LOG_FILE = Path(__file__).resolve().parent / "training-log.jsonl"
IMPROVE_LOG = Path(__file__).resolve().parent / "improvements.jsonl"


def analyze_bad_feedback(skill_name: str) -> dict:
    """Find common patterns in bad feedback for a skill."""
    bad_entries = []
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            entry = json.loads(line)
            if entry.get("agent") == skill_name and entry.get("feedback") == "bad":
                bad_entries.append(entry)

    if not bad_entries:
        return {"found": False, "reason": "No bad feedback"}

    # Extract feedback text patterns
    feedback_texts = [e.get("feedback_text", "") for e in bad_entries if e.get("feedback_text")]
    
    # Common issue extraction (simple keyword-based)
    issues = Counter()
    for text in feedback_texts:
        text_lower = text.lower()
        if "generic" in text_lower:
            issues["too_generic"] += 1
        if "specific" in text_lower or "detail" in text_lower:
            issues["lacks_specificity"] += 1
        if "brand" in text_lower or "color" in text_lower or "logo" in text_lower:
            issues["missing_brand_context"] += 1
        if "template" in text_lower or "placeholder" in text_lower:
            issues["template_like"] += 1
        if "long" in text_lower or "wordy" in text_lower:
            issues["too_long"] += 1
        if "short" in text_lower or "brief" in text_lower:
            issues["too_short"] += 1
        if "tone" in text_lower:
            issues["wrong_tone"] += 1
        if "format" in text_lower or "structure" in text_lower:
            issues["wrong_format"] += 1

    # Get the most common issue
    top_issues = issues.most_common(3)

    return {
        "found": True,
        "bad_count": len(bad_entries),
        "feedback_texts": feedback_texts,
        "top_issues": top_issues,
        "suggested_rules": generate_rules(top_issues),
    }


def generate_rules(issues: list) -> list:
    """Generate new rules based on common issues."""
    rules = []
    for issue, count in issues:
        rule_map = {
            "too_generic": "Never write generic template text. Reference the specific project, client, or asset in every sentence.",
            "lacks_specificity": "Check project memory before writing. Reference specific colors, files, decisions, or timelines.",
            "missing_brand_context": "Reference brand assets, colors, logos, or approved directions from previous discussions.",
            "template_like": "Do not use placeholders like [Name]. Use actual names or omit the greeting.",
            "too_long": "Keep under 150 words. One paragraph + bullet list max.",
            "too_short": "Include at least one specific detail and one clear next step.",
            "wrong_tone": "Match the client's tone from their last message.",
            "wrong_format": "Follow the exact output format specified in the skill body.",
        }
        if issue in rule_map:
            rules.append(rule_map[issue])
    return rules


def patch_skill(skill_name: str, rules: list) -> dict:
    """Patch SKILL.md with new rules."""
    skill_dir = SKILLS_ROOT / skill_name
    skill_md = skill_dir / "SKILL.md"
    
    if not skill_md.exists():
        return {"success": False, "error": f"Skill {skill_name} not found"}

    content = skill_md.read_text(encoding="utf-8")
    original = content

    # Find the Rules section
    rules_section_match = re.search(r'(##\s*Rules\s*\n)(.*?)(?=\n##|\Z)', content, re.DOTALL)
    
    if rules_section_match:
        rules_start = rules_section_match.start(2)
        rules_end = rules_end_match.end(2) if (rules_end_match := rules_section_match) else len(content)
        existing_rules = rules_section_match.group(2)
        
        # Add new rules that don't already exist
        new_rules = []
        for rule in rules:
            if rule not in content:
                new_rules.append(rule)
        
        if not new_rules:
            return {"success": False, "reason": "All suggested rules already present"}

        # Insert new rules
        new_rules_text = "\n".join(f"- {rule}" for rule in new_rules)
        content = content[:rules_end] + "\n" + new_rules_text + content[rules_end:]
    else:
        # No Rules section — append one
        new_rules_text = "\n".join(f"- {rule}" for rule in rules)
        content += f"\n\n## Rules (auto-added)\n\n{new_rules_text}\n"

    if content == original:
        return {"success": False, "reason": "No changes needed"}

    skill_md.write_text(content, encoding="utf-8")

    # Log improvement
    improvement = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "skill": skill_name,
        "action": "patched_rules",
        "rules_added": len(new_rules),
        "rules": new_rules,
    }
    with open(IMPROVE_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(improvement) + "\n")

    return {
        "success": True,
        "skill": skill_name,
        "version_bump": True,
        "rules_added": len(new_rules),
        "rules": new_rules,
    }


def improve_skill(skill_name: str) -> dict:
    """Main entry: analyze + patch a skill."""
    analysis = analyze_bad_feedback(skill_name)
    
    if not analysis["found"]:
        return {"success": False, **analysis}

    if not analysis["suggested_rules"]:
        return {"success": False, "reason": "No actionable patterns found in feedback"}

    return patch_skill(skill_name, analysis["suggested_rules"])


def improve_all() -> list:
    """Auto-improve all skills that have bad feedback."""
    results = []
    
    # Find all skills with bad feedback
    bad_skills = set()
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            entry = json.loads(line)
            if entry.get("feedback") == "bad":
                bad_skills.add(entry.get("agent"))

    for skill_name in sorted(bad_skills):
        print(f"\nAnalyzing: {skill_name}")
        result = improve_skill(skill_name)
        results.append(result)
        if result.get("success"):
            print(f"  ✓ Patched: {result['rules_added']} rules added")
            for rule in result["rules"]:
                print(f"    - {rule}")
        else:
            print(f"  → {result.get('reason', 'No action')}")

    return results


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Auto-improve skills from feedback")
    parser.add_argument("skill", nargs="?", help="Specific skill to improve")
    parser.add_argument("--all", action="store_true", help="Improve all skills with bad feedback")
    args = parser.parse_args()

    if args.all:
        improve_all()
    elif args.skill:
        result = improve_skill(args.skill)
        print(json.dumps(result, indent=2))
    else:
        print("Usage: python auto_improve.py [skill] or python auto_improve.py --all")
        print("\nSkills with bad feedback:")
        bad_skills = set()
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                entry = json.loads(line)
                if entry.get("feedback") == "bad":
                    bad_skills.add(entry.get("agent"))
        for s in sorted(bad_skills):
            print(f"  - {s}")


if __name__ == "__main__":
    main()
