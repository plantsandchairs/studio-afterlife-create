#!/usr/bin/env python3
"""Studio Create combined static + API server."""

import json
import os
import subprocess
import sys
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.abspath(__file__))
SKILLS_DIR = os.path.join(ROOT, "skills")
RATINGS_FILE = os.path.join(ROOT, "hub-ratings.json")


def load_ratings():
    if os.path.exists(RATINGS_FILE):
        with open(RATINGS_FILE, "r") as f:
            return json.load(f)
    return {}


def save_ratings(ratings):
    with open(RATINGS_FILE, "w") as f:
        json.dump(ratings, f, indent=2)


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Quieter logs
        pass

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/studio-afterlife/create/api/install-skill":
            self.handle_install_skill(parsed.query)
            return
        if parsed.path == "/studio-afterlife/create/hub-ratings.json":
            self.handle_get_ratings()
            return
        # Default static file serving
        super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/studio-afterlife/create/api/rate-skill":
            self.handle_rate_skill()
            return
        self.send_error(404)

    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_install_skill(self, query):
        params = parse_qs(query)
        name = params.get("name", [""])[0]
        source = params.get("source", [""])[0]
        if not name or not source:
            self.send_json({"ok": False, "error": "Missing name or source"}, 400)
            return

        # Use the existing install_github_skills.py if available
        installer = os.path.join(ROOT, "scripts", "install_github_skills.py")
        if os.path.exists(installer):
            try:
                result = subprocess.run(
                    [sys.executable, installer, name],
                    capture_output=True, text=True, timeout=60
                )
                ok = result.returncode == 0
                self.send_json({
                    "ok": ok,
                    "stdout": result.stdout,
                    "stderr": result.stderr,
                }, 200 if ok else 500)
                return
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 500)
                return

        # Fallback: mark as installed by creating directory
        skill_dir = os.path.join(SKILLS_DIR, name)
        os.makedirs(skill_dir, exist_ok=True)
        with open(os.path.join(skill_dir, "SKILL.md"), "w") as f:
            f.write(f"---\nname: {name}\nsource: {source}\n---\n# {name}\n")
        self.send_json({"ok": True, "message": f"Installed {name}"})

    def handle_get_ratings(self):
        ratings = load_ratings()
        self.send_json(ratings)

    def handle_rate_skill(self):
        content_len = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_len).decode()
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            self.send_json({"ok": False, "error": "Invalid JSON"}, 400)
            return

        name = data.get("name")
        stars = data.get("stars")
        comment = data.get("comment", "")
        if not name or not isinstance(stars, int) or not (1 <= stars <= 5):
            self.send_json({"ok": False, "error": "Invalid rating"}, 400)
            return

        ratings = load_ratings()
        if name not in ratings:
            ratings[name] = {"avg": 0, "count": 0, "reviews": []}
        ratings[name]["reviews"].append({
            "stars": stars,
            "comment": comment,
            "date": __import__("datetime").datetime.now().isoformat(),
        })
        total = sum(r["stars"] for r in ratings[name]["reviews"])
        ratings[name]["count"] = len(ratings[name]["reviews"])
        ratings[name]["avg"] = round(total / ratings[name]["count"], 2)
        save_ratings(ratings)
        self.send_json({"ok": True, "rating": ratings[name]})


def run(port=7845):
    os.chdir(os.path.dirname(os.path.dirname(ROOT)))  # Serve from repo root
    server = HTTPServer(("", port), Handler)
    print(f"Studio Create server on http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    run()
