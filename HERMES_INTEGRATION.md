# Hermes Integration Guide

Research-backed integration patterns for Studio Create with Hermes agents.

## Why Hermes

Hermes agents excel at:
- **Automation** — handling boring chores so Eric focuses on design
- **Custom skills** — each agent is a skill that can be triggered on demand
- **Persistent memory** — remembers context across sessions
- **Multi-agent isolation** — one container per agent, easier scaling
- **Tool integration** — Telegram, Discord, CLI, web UI

## Skill Architecture

Each Studio Create agent maps to a Hermes skill:

```
studio-afterlife/create/agents/intake.md → hermes skill: studio-intake
studio-afterlife/create/agents/social.md → hermes skill: studio-social
studio-afterlife/create/agents/content.md → hermes skill: studio-content
```

## Hermes Skill Format

```yaml
# ~/.hermes/skills/studio-intake.yaml
name: studio-intake
description: Turn messy client input into structured briefs
trigger:
  - "intake"
  - "brief"
  - "client input"
prompt: |
  You are the Intake Agent for Plants and Chairs Design Studio.
  [full prompt from agents/intake.md]
memory: true
output_format: json
```

## Multi-Agent Setup

Recommended: one container per agent for isolated context.

```bash
# docker-compose.yml
services:
  intake-agent:
    image: hermes-agent
    volumes:
      - ./agents/intake.md:/app/skill.md
      - ./training-log.jsonl:/app/training.jsonl
  social-agent:
    image: hermes-agent
    volumes:
      - ./agents/social.md:/app/skill.md
      - ./training-log.jsonl:/app/training.jsonl
```

## Memory Configuration

Hermes memory helps agents remember:
- Client preferences from past projects
- Which directions Eric liked
- Tone adjustments from feedback
- Production specs per vendor

```yaml
memory:
  type: persistent
  store: ./.hermes-memory/
  scope: per-project
```

## Telegram Integration

```bash
# Trigger agents from phone
/hermes intake "Client wants a hoodie drop"
/hermes social "New brand launch post"
/hermes production "Check these files"
```

## Auto-Skill Creation

Hermes can auto-generate skills from successful tasks:

```text
Eric: "Create a proposal for Jay Lowry"
Agent: [generates proposal]
Eric: [gives 5 stars]
Hermes: "Save this as skill: studio-proposal-jay-lowry"
```

## Model Routing

| Task | Model |
|------|-------|
| Intake, strategy, proposals | Claude Sonnet |
| Code, UI, web builds | Kimi K2.6 |
| Huge briefs, PDFs, screenshots | Gemini Pro |
| Quick summaries, triage | Gemini Flash |
| Scripts, automation | Devstral / Codestral |
| Private notes, drafts | Local Ollama |

## Verification Steps

Every agent output should include verification:

```text
What I checked:
☐ Client name is correct
☐ Deliverables match brief
☐ No invented assets
☐ Production specs are realistic
☐ Tone matches Eric's style
```

## Permission Boundaries

| Can Auto | Needs Approval |
|----------|---------------|
| Drafts, summaries, checklists | Client messages |
| Folder structures, prompts | Proposals, pricing |
| QA notes, internal memory | Final file delivery |
| Task lists, copy options | Public posts |

## RLHF Loop with Hermes

```
Eric runs agent → Rates output → Hermes logs feedback
     ↑                                      |
     └────── Fine-tuned model improves ─────┘
```

## Resources

- r/hermesagent
- r/AI_Agents
- r/LLMDevs
- https://github.com/pavolbiely/hermesum (alternative WebUI)
