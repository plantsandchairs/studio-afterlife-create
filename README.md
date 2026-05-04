# Studio Create

Content creation tool with reinforcement learning feedback for Plants and Chairs Design Studio.

## What It Does

Runs design pipeline agents from terminal, captures outputs, and logs human feedback as training data for LLM fine-tuning.

## Agents Available

| Agent | Purpose |
|-------|---------|
| `intake` | Turn messy client input into structured briefs |
| `creative_director` | Generate 3 design directions |
| `strategy` | Brand positioning, audience, messaging |
| `content` | Headlines, copy, CTAs, product descriptions |
| `social` | Instagram, LinkedIn, carousel content |
| `portfolio` | Case studies, Behance posts, project writeups |
| `client_reply` | Professional client messages in Eric's tone |
| `production` | Production checklists, file specs, risks |
| `qa` | Blunt pre-client feedback |
| `proposal` | Project proposals with pricing |

## CLI Usage

```bash
# List agents
python studio-afterlife/create/cli.py --list

# Run an agent with piped input
cat client-email.txt | python studio-afterlife/create/cli.py intake -i - -p "pc-029-jay-lowry"

# Run an agent with inline text
echo "Need Instagram posts for new brand launch" | python studio-afterlife/create/cli.py social -i - -p "pc-023-univerze"

# Run without project
cat brief.md | python studio-afterlife/create/cli.py creative_director -i -
```

## How It Works

1. **Agent runs** → builds a full prompt from the agent template + your input + project context
2. **Prompt copies to clipboard** → paste into Claude, Kimi, ChatGPT, or local model
3. **Paste response back** → output is saved to `outputs/` and logged to `training-log.jsonl`
4. **Rate in dashboard** → open `dashboard.html` to thumbs up/down, star rate, and add text feedback

## Training Data

Every output is logged with:
- Agent name
- Project context
- Input preview
- Full output
- Human feedback (good/bad/neutral)
- Star rating (1-5)
- Text feedback (why it was good or bad)

Export from dashboard:
- **All data** → full training dataset
- **Good only** → high-quality examples for fine-tuning

## Web Dashboard

Open in browser (server must be running from repo root):

```
http://localhost:7845/studio-afterlife/create/dashboard.html
```

Shows:
- All agent outputs
- Agent performance scores
- Good/bad ratios
- Average ratings per agent
- Export buttons for training data

## Reinforcement Loop

```
Run agent → Get output → Rate it → Log feedback → Export good examples → Fine-tune LLM
     ↑                                                                  |
     └────────────────── Better outputs over time ──────────────────────┘
```

## Files

```
studio-afterlife/create/
  cli.py              # Terminal tool
  dashboard.html      # Web review + feedback UI
  agents/             # Agent prompt templates
    intake.md
    creative_director.md
    content.md
    social.md
    portfolio.md
    client_reply.md
    production.md
    qa.md
    proposal.md
    strategy.md
  outputs/            # Saved agent outputs
  training-log.jsonl  # Feedback dataset
```
