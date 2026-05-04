#!/usr/bin/env python3
"""Autonomous systems: router, scheduler, auto-feedback."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from skill_manager import skills_list, build_skill_invocation_message

ROOT = Path(__file__).resolve().parent
SCHEDULE_FILE = ROOT / ".schedule.json"
ROUTER_LOG = ROOT / "router-log.jsonl"

# Auto-router: match input to best skill

def route_skill(user_input: str) -> dict:
    """Analyze input and return the best matching skill."""
    user_lower = user_input.lower()
    skills = skills_list()

    scores = []
    for skill in skills:
        score = 0
        name = skill["name"]
        desc = skill.get("description", "").lower()
        tags = skill.get("tags", [])
        category = skill.get("category", "").lower()

        # Direct keyword matches in description
        for word in user_lower.split():
            if len(word) > 3 and word in desc:
                score += 2
            if word in name.lower():
                score += 3

        # Category match
        for word in user_lower.split():
            if word in category:
                score += 1

        # Special triggers
        triggers = {
            "intake": ["client", "email", "brief", "input", "message", "job", "project"],
            "creative_director": ["direction", "concept", "design", "visual", "logo", "brand"],
            "content": ["copy", "headline", "caption", "text", "write", "word"],
            "social": ["instagram", "linkedin", "post", "carousel", "reel", "story"],
            "portfolio": ["case study", "behance", "writeup", "project page"],
            "client_reply": ["reply", "email back", "respond", "message client"],
            "production": ["production", "print", "export", "deliver", "handoff"],
            "qa": ["review", "feedback", "critique", "check", "audit"],
            "proposal": ["proposal", "quote", "price", "estimate", "scope"],
            "strategy": ["strategy", "positioning", "audience", "messaging"],
            "autoshorts": ["short", "clip", "video", "tiktok", "viral", "reel"],
            "figma": ["figma", "design file", "component", "mockup"],
            "screenshot": ["screenshot", "capture", "image"],
            "security-best-practices": ["security", "vulnerability", "audit"],
        }

        for trigger_skill, keywords in triggers.items():
            if name == trigger_skill:
                for kw in keywords:
                    if kw in user_lower:
                        score += 5

        if score > 0:
            scores.append({"skill": skill, "score": score})

    scores.sort(key=lambda x: x["score"], reverse=True)

    # Log routing decision
    log_entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "input_preview": user_input[:200],
        "candidates": [{"name": s["skill"]["name"], "score": s["score"]} for s in scores[:5]],
        "selected": scores[0]["skill"]["name"] if scores else None,
    }
    with open(ROUTER_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(log_entry) + "\n")

    if not scores:
        return {"selected": None, "confidence": 0, "alternatives": []}

    top = scores[0]
    confidence = min(top["score"] / 10, 1.0)

    return {
        "selected": top["skill"]["name"],
        "confidence": round(confidence, 2),
        "alternatives": [s["skill"]["name"] for s in scores[1:4]],
        "cmd": "/" + top["skill"]["name"].replace("_", "-"),
    }


# Scheduler: run skills on a schedule

def add_schedule(skill: str, cron: str, input_file: str | None = None, project: str | None = None):
    """Add a scheduled skill run."""
    schedules = []
    if SCHEDULE_FILE.exists():
        schedules = json.loads(SCHEDULE_FILE.read_text())

    schedules.append({
        "skill": skill,
        "cron": cron,
        "input_file": input_file,
        "project": project,
        "enabled": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })

    SCHEDULE_FILE.write_text(json.dumps(schedules, indent=2))
    return {"success": True, "message": f"Scheduled {skill} at {cron}"}


def list_schedules() -> list:
    if not SCHEDULE_FILE.exists():
        return []
    return json.loads(SCHEDULE_FILE.read_text())


# Auto-feedback: rate outputs from engagement metrics

def auto_rate_from_metrics(output_entry: dict, metrics: dict) -> dict:
    """Automatically rate an output based on engagement metrics."""
    views = metrics.get("views", 0)
    likes = metrics.get("likes", 0)
    comments = metrics.get("comments", 0)
    shares = metrics.get("shares", 0)

    # Composite score formula
    engagement_rate = (likes + comments * 2 + shares * 3) / max(views, 1)

    if engagement_rate > 0.1:
        rating = 5
        feedback = "good"
    elif engagement_rate > 0.05:
        rating = 4
        feedback = "good"
    elif engagement_rate > 0.02:
        rating = 3
        feedback = "neutral"
    elif engagement_rate > 0.01:
        rating = 2
        feedback = "bad"
    else:
        rating = 1
        feedback = "bad"

    return {
        "rating": rating,
        "feedback": feedback,
        "confidence": round(min(engagement_rate * 10, 1.0), 2),
        "metrics": metrics,
        "reason": f"engagement_rate={engagement_rate:.3f}, views={views}, likes={likes}",
    }


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Studio Create Autonomy Systems")
    subparsers = parser.add_subparsers(dest="command")

    route_parser = subparsers.add_parser("route", help="Route input to best skill")
    route_parser.add_argument("input", help="User input text")

    schedule_parser = subparsers.add_parser("schedule", help="Add scheduled run")
    schedule_parser.add_argument("skill", help="Skill name")
    schedule_parser.add_argument("--cron", required=True, help="Cron expression")
    schedule_parser.add_argument("--input-file", help="Input file")
    schedule_parser.add_argument("--project", help="Project ID")

    list_parser = subparsers.add_parser("list-schedules", help="List scheduled runs")

    rate_parser = subparsers.add_parser("auto-rate", help="Auto-rate from metrics")
    rate_parser.add_argument("--views", type=int, default=0)
    rate_parser.add_argument("--likes", type=int, default=0)
    rate_parser.add_argument("--comments", type=int, default=0)
    rate_parser.add_argument("--shares", type=int, default=0)

    args = parser.parse_args()

    if args.command == "route":
        result = route_skill(args.input)
        print(json.dumps(result, indent=2))
    elif args.command == "schedule":
        result = add_schedule(args.skill, args.cron, args.input_file, args.project)
        print(json.dumps(result, indent=2))
    elif args.command == "list-schedules":
        print(json.dumps(list_schedules(), indent=2))
    elif args.command == "auto-rate":
        metrics = {"views": args.views, "likes": args.likes, "comments": args.comments, "shares": args.shares}
        result = auto_rate_from_metrics({}, metrics)
        print(json.dumps(result, indent=2))
    else:
        print("Usage: python autonomous.py [route|schedule|list-schedules|auto-rate]")


if __name__ == "__main__":
    main()
