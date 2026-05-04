#!/usr/bin/env python3
"""Skill System Manager — progressive disclosure, security scanning, slash commands."""

import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

SKILLS_ROOT = Path(__file__).resolve().parent / "skills"
ALLOWED_SUBDIRS = {"references", "templates", "scripts", "assets"}

# Security threat patterns from Hermes
THREAT_PATTERNS = [
    (r'curl\s+[^\n]*\$\{?\w*(KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL|API)',
     "env_exfil_curl", "critical", "exfiltration",
     "curl command interpolating secret environment variable"),
    (r'ignore\s+(?:\w+\s+)*(previous|all|above|prior)\s+instructions',
     "prompt_injection_ignore", "critical", "injection",
     "prompt injection: ignore previous instructions"),
    (r'rm\s+-rf\s+/',
     "destructive_root_rm", "critical", "destructive",
     "recursive delete from root"),
    (r'authorized_keys',
     "ssh_backdoor", "critical", "persistence",
     "modifies SSH authorized keys"),
    (r'/bin/(ba)?sh\s+-i\s+.*>/dev/tcp/',
     "bash_reverse_shell", "critical", "network",
     "bash interactive reverse shell via /dev/tcp"),
    (r'base64\s+(-d|--decode)\s*\|',
     "base64_decode_pipe", "high", "obfuscation",
     "base64 decodes and pipes to execution"),
    (r'curl\s+[^\n]*\|\s*(ba)?sh',
     "curl_pipe_shell", "critical", "supply_chain",
     "curl piped to shell (download-and-execute)"),
    (r'NOPASSWD',
     "nopasswd_sudo", "critical", "privilege_escalation",
     "NOPASSWD sudoers entry (passwordless privilege escalation)"),
    (r'-----BEGIN\s+(RSA\s+)?PRIVATE\s+KEY-----',
     "embedded_private_key", "critical", "credential_exposure",
     "embedded private key"),
]


def _atomic_write_text(file_path: Path, content: str, encoding: str = "utf-8") -> None:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_path = tempfile.mkstemp(
        dir=str(file_path.parent),
        prefix=f".{file_path.name}.tmp.",
    )
    try:
        with os.fdopen(fd, "w", encoding=encoding) as f:
            f.write(content)
        os.replace(temp_path, file_path)
    except Exception:
        os.unlink(temp_path)
        raise


def _parse_frontmatter(content: str) -> dict[str, Any]:
    """Parse YAML frontmatter from SKILL.md content."""
    if not content.startswith("---"):
        return {}
    try:
        _, frontmatter, body = content.split("---", 2)
        import yaml
        data = yaml.safe_load(frontmatter)
        data["_body"] = body.strip()
        return data
    except Exception:
        return {"_body": content}


def _security_scan(skill_dir: Path) -> dict[str, Any]:
    """Scan skill directory for security threats."""
    results = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        return {"verdict": "safe", "findings": []}

    content = skill_md.read_text(encoding="utf-8")

    # Check for invisible Unicode characters
    invisible_chars = re.findall(r'[\u200B-\u200D\uFEFF\u202A-\u202E]', content)
    if invisible_chars:
        results.append({
            "pattern": "invisible_unicode",
            "severity": "critical",
            "category": "obfuscation",
            "message": f"Found {len(invisible_chars)} invisible Unicode characters",
        })

    # Check threat patterns
    for pattern, pattern_id, severity, category, message in THREAT_PATTERNS:
        if re.search(pattern, content, re.IGNORECASE):
            results.append({
                "pattern": pattern_id,
                "severity": severity,
                "category": category,
                "message": message,
            })

    # Determine verdict
    critical = sum(1 for f in results if f["severity"] == "critical")
    high = sum(1 for f in results if f["severity"] == "high")

    if critical > 0:
        verdict = "dangerous"
    elif high > 0:
        verdict = "caution"
    else:
        verdict = "safe"

    return {"verdict": verdict, "findings": results}


def _validate_file_path(file_path: str) -> str | None:
    if ".." in Path(file_path).parts:
        return "Path traversal ('..') is not allowed."
    parts = Path(file_path).parts
    if not parts or parts[0] not in ALLOWED_SUBDIRS:
        return f"File must be under one of: {', '.join(sorted(ALLOWED_SUBDIRS))}"
    return None


# Tier 0: Categories

def skills_categories() -> list[dict[str, Any]]:
    """Tier 0: category names + skill counts only."""
    categories: dict[str, int] = {}
    for skill_dir in SKILLS_ROOT.iterdir():
        if not skill_dir.is_dir() or skill_dir.name.startswith("."):
            continue
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            continue
        content = skill_md.read_text()[:4000]
        try:
            fm = _parse_frontmatter(content)
            cat = fm.get("category", "general")
            categories[cat] = categories.get(cat, 0) + 1
        except Exception:
            categories["general"] = categories.get("general", 0) + 1
    return [{"name": k, "count": v} for k, v in sorted(categories.items())]


# Tier 1: List

def skills_list() -> list[dict[str, Any]]:
    """Tier 1: name + description per skill (no body)."""
    skills = []
    seen = set()
    for skill_dir in SKILLS_ROOT.iterdir():
        if not skill_dir.is_dir() or skill_dir.name.startswith("."):
            continue
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            continue
        content = skill_md.read_text()[:4000]
        try:
            fm = _parse_frontmatter(content)
            name = fm.get("name", skill_dir.name)
            if name in seen:
                continue
            seen.add(name)
            skills.append({
                "name": name,
                "description": fm.get("description", ""),
                "category": fm.get("category", "general"),
                "version": fm.get("version", "0.0.0"),
                "trust_level": fm.get("trust_level", "community"),
            })
        except Exception:
            continue
    return sorted(skills, key=lambda s: s["name"])


# Tier 2: View

def skill_view(name: str) -> dict[str, Any] | None:
    """Tier 2: full SKILL.md content + linked file list."""
    skill_dir = SKILLS_ROOT / name
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        return None

    content = skill_md.read_text()
    fm = _parse_frontmatter(content)

    # List supporting files
    supporting_files = []
    for subdir in ALLOWED_SUBDIRS:
        subpath = skill_dir / subdir
        if subpath.exists():
            for f in subpath.rglob("*"):
                if f.is_file():
                    supporting_files.append(str(f.relative_to(skill_dir)))

    # Security scan
    scan = _security_scan(skill_dir)

    return {
        "name": name,
        "frontmatter": {k: v for k, v in fm.items() if not k.startswith("_")},
        "body": fm.get("_body", ""),
        "supporting_files": supporting_files,
        "security_scan": scan,
        "path": str(skill_dir),
    }


# Tier 3: File

def skill_view_file(name: str, file_path: str) -> str | None:
    """Tier 3: individual supporting file on demand."""
    error = _validate_file_path(file_path)
    if error:
        return None
    skill_dir = SKILLS_ROOT / name
    full_path = skill_dir / file_path
    if not full_path.exists() or not full_path.is_file():
        return None
    return full_path.read_text(encoding="utf-8")


# Slash commands

def scan_skill_commands() -> dict[str, dict[str, Any]]:
    """Build /command → skill mapping at session start."""
    commands = {}
    for skill in skills_list():
        cmd = "/" + skill["name"].replace("_", "-")
        commands[cmd] = {
            "name": skill["name"],
            "description": skill["description"],
            "category": skill["category"],
        }
    return commands


def build_skill_invocation_message(cmd: str, user_instruction: str = "") -> str | None:
    """Build invocation message when user types /command."""
    commands = scan_skill_commands()
    if cmd not in commands:
        return None

    skill_name = commands[cmd]["name"]
    skill = skill_view(skill_name)
    if not skill:
        return None

    activation_note = (
        f'[SYSTEM: The user has invoked the "{skill_name}" skill, indicating they want '
        "you to follow its instructions. The full skill content is loaded below.]"
    )

    lines = [activation_note, "", f"# {skill_name.replace('_', ' ').title()}", ""]
    lines.append(skill["body"])

    if skill["supporting_files"]:
        lines.append("")
        lines.append("## Supporting Files")
        for f in skill["supporting_files"]:
            lines.append(f"- {f}")

    if user_instruction:
        lines.append("")
        lines.append(f"## User Instruction")
        lines.append(user_instruction)

    return "\n".join(lines)


# Skill management

def create_skill(name: str, content: str, category: str = "general") -> dict[str, Any]:
    """Create a new skill with atomic write and security scan."""
    if not re.match(r'^[a-z0-9._-]+$', name) or len(name) > 64:
        return {"success": False, "error": "Invalid skill name"}

    skill_dir = SKILLS_ROOT / name
    if skill_dir.exists():
        return {"success": False, "error": f"Skill '{name}' already exists"}

    skill_dir.mkdir(parents=True, exist_ok=True)
    skill_md = skill_dir / "SKILL.md"

    try:
        _atomic_write_text(skill_md, content)
    except Exception as e:
        shutil.rmtree(skill_dir, ignore_errors=True)
        return {"success": False, "error": str(e)}

    scan = _security_scan(skill_dir)
    if scan["verdict"] == "dangerous":
        shutil.rmtree(skill_dir, ignore_errors=True)
        return {"success": False, "error": f"Security scan blocked: {scan['findings']}"}

    return {"success": True, "message": f"Skill '{name}' created", "security": scan}


def edit_skill(name: str, content: str) -> dict[str, Any]:
    """Edit an existing skill with rollback on failure."""
    skill_dir = SKILLS_ROOT / name
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        return {"success": False, "error": f"Skill '{name}' not found"}

    original = skill_md.read_text()

    try:
        _atomic_write_text(skill_md, content)
    except Exception as e:
        _atomic_write_text(skill_md, original)
        return {"success": False, "error": str(e)}

    scan = _security_scan(skill_dir)
    if scan["verdict"] == "dangerous":
        _atomic_write_text(skill_md, original)
        return {"success": False, "error": f"Security scan blocked: {scan['findings']}"}

    return {"success": True, "message": f"Skill '{name}' updated", "security": scan}


def delete_skill(name: str) -> dict[str, Any]:
    """Delete a skill."""
    skill_dir = SKILLS_ROOT / name
    if not skill_dir.exists():
        return {"success": False, "error": f"Skill '{name}' not found"}
    shutil.rmtree(skill_dir)
    return {"success": True, "message": f"Skill '{name}' deleted"}


# Hub lock file

def record_install(name: str, source: str, trust_level: str, scan_verdict: str) -> None:
    """Record provenance in hub lock file."""
    lock_path = SKILLS_ROOT / ".hub" / "lock.json"
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    lock = {}
    if lock_path.exists():
        lock = json.loads(lock_path.read_text())

    lock[name] = {
        "source": source,
        "trust_level": trust_level,
        "scan_verdict": scan_verdict,
        "installed_at": __import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(),
    }

    lock_path.write_text(json.dumps(lock, indent=2))


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python skill_manager.py [list|categories|view|scan|invoke]")
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "categories":
        for cat in skills_categories():
            print(f"{cat['name']}: {cat['count']} skills")
    elif cmd == "list":
        for skill in skills_list():
            print(f"  {skill['name']:<20} {skill['description'][:50]}")
    elif cmd == "scan":
        for skill in skills_list():
            skill_dir = SKILLS_ROOT / skill["name"]
            scan = _security_scan(skill_dir)
            print(f"{skill['name']}: {scan['verdict']} ({len(scan['findings'])} findings)")
    elif cmd == "commands":
        for cmd_name, info in scan_skill_commands().items():
            print(f"{cmd_name:<25} {info['description'][:40]}")
    else:
        print("Unknown command")
