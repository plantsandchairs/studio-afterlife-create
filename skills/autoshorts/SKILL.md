---
name: autoshorts
version: 2.0.0
description: Daily pipeline that picks one long video from a folder, transcribes it with Whisper, uses Gemini 3 Flash multimodal to find every viral short-form moment, cuts each candidate with FFmpeg, adds a hook-text overlay, presents the candidates to the user for approval, and publishes the approved clips to TikTok / Instagram Reels / YouTube Shorts via the Upload-Post API. Use when the user wants to create shorts/reels/clips from longer videos, mentions autoshorts, viral clips, or content repurposing, or asks for the daily clip batch.
platforms: [darwin, linux]
category: content
prerequisites:
  commands: [ffmpeg, python3]
required_environment_variables:
  - name: GEMINI_API_KEY
    prompt: "Enter your Gemini API key"
    help: "https://aistudio.google.com/apikey"
  - name: UPLOAD_POST_API_KEY
    prompt: "Enter your Upload-Post API key"
    help: "https://app.upload-post.com"
  - name: UPLOAD_POST_PROFILE
    prompt: "Enter your Upload-Post profile name"
    help: "Manage Users in https://app.upload-post.com"
tags: [video, shorts, tiktok, instagram, youtube, viral, content]
related_skills: [social, content, portfolio]
author: mutonby
license: MIT
homepage: https://github.com/mutonby/skill-autoshorts
trust_level: community
---

# AutoShorts — Daily Viral Clip Pipeline

Pipeline tooling lives at `~/Documents/skill-autoshorts/`. Each day this skill picks ONE long video from `INPUT_FOLDER`, extracts every viable short-form clip (Gemini 3 Flash decides), shows them to the user for approval, and publishes the approved ones via Upload-Post.

## Setup (only if not yet configured)

### 1. Python environment
```bash
cd ~/Documents/skill-autoshorts && python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt
```

### 2. FFmpeg
Required system binary. Verify with `ffmpeg -version`. Install with `brew install ffmpeg` if missing.

### 3. `.env`
File lives at `~/Documents/skill-autoshorts/.env`. Required keys:

```
UPLOAD_POST_API_KEY=...
UPLOAD_POST_PROFILE=...
GEMINI_API_KEY=...
INPUT_FOLDER=/abs/path/to/long/videos
OUTPUT_FOLDER=/abs/path/to/clip/output
WHISPER_MODEL=medium
TIMEZONE=Europe/Madrid
```

If a required key is missing, ask the user for it before continuing.

### 4. Upload-Post account
- Sign up at https://upload-post.com
- Connect TikTok, Instagram, and YouTube via OAuth
- Create a profile in Manage Users
- Generate an API key in Settings

## Daily workflow

### Step 0 — Preflight
Check environment, ask for missing keys, verify platform health.

### Step 1 — Pick the video
```bash
python autoshorts.py pick
```
Returns JSON with next unprocessed video (newest mtime first).

### Step 2 — Transcribe
```bash
python autoshorts.py transcribe ""
```
Writes `output/<video>/transcript.json` with per-word timestamps.

### Step 3 — Analyze with Gemini 3 Flash
```bash
python autoshorts.py analyze ""
```
Finds every viable short-form moment (20–60s), snapped to word boundaries.
Output: `output/<video>/clips.json`

### Step 4 — Cut and add hook overlay
For each clip, extract and add hook text:
```bash
python autoshorts.py extract "" --start <s> --end <e>
python autoshorts.py hook "clip.mp4" --text "..." --duration 3
```

### Step 4.5 — Visual QA
Preview each clip at t=1.0s and verify hook renders cleanly.

### Step 5 — Present to user
Show markdown table with ID, Duration, Hook, Score, QA, Reason, File.
Ask which IDs to publish.

### Step 6 — Generate platform metadata
Write TikTok title (max 90 chars), Instagram caption (500–800 chars), YouTube title (40–60 chars).

### Step 7 — Schedule publishing
```bash
python autoshorts.py publish "clip.mp4" --platforms tiktok,instagram,youtube --schedule "..."
```
Always run `--dry-run` first.

### Step 8 — Mark processed
```bash
python autoshorts.py mark-processed "" --clips-generated <n> --clips-published <m>
```

## Weekly learning loop (`learn`)

```bash
python autoshorts.py learn
```

- Reads engagement analytics from Upload-Post
- Compares winners (top 20%) vs losers (bottom 20%)
- Updates `learnings/HOT.md` with patterns that work
- HOT.md feeds back into future Gemini prompts automatically

## Rules
- Always confirm before heavy ffmpeg work
- Always confirm before publishing
- Never reprocess without user permission
- All clip files use absolute paths for messenger attachment
- Hook text stays in video's language
- Free tier: 10 uploads/month — warn user if quota exceeded
