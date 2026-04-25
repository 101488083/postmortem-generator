# AI Postmortem Generator

Paste a Slack conversation or meeting transcript about a production incident — AI reads it and generates a complete, structured, blameless postmortem report in seconds.

![Python](https://img.shields.io/badge/Python-3.10+-blue?style=flat-square&logo=python)
![Flask](https://img.shields.io/badge/Flask-3.0-green?style=flat-square&logo=flask)
![Claude AI](https://img.shields.io/badge/Claude-AI%20Powered-orange?style=flat-square)

---

## The problem it solves

After a production incident, engineers spend 1–2 hours:
- Re-reading Slack threads to reconstruct the timeline
- Writing up root cause, impact, contributing factors
- Formatting the postmortem document
- Making sure nothing was missed

This tool does all of that in **under 30 seconds**.

---

## How it works

```
Paste Slack / meeting text
         ↓
  Claude reads the conversation
         ↓
  Extracts: timeline · root cause · impact · action items
         ↓
  Generates structured blameless postmortem
         ↓
  Export as Markdown or .txt
```

---

## Features

- **Two input modes** — Slack conversation or meeting transcript
- **File upload** — drag and drop a `.txt` file
- **Sample data** — built-in example for instant demo
- **AI extraction** — timeline, root cause, contributing factors, impact, what went well/poorly, action items, lessons learned
- **Export** — copy as Markdown or download as `.txt`
- **History** — all generated reports saved in session
- **API status indicator** — shows if Claude key is configured

---

## Quick Start

```bash
git clone https://github.com/YOUR_USERNAME/postmortem-generator.git
cd postmortem-generator

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt

set ANTHROPIC_API_KEY=sk-ant-YOUR-KEY   # Windows
# export ANTHROPIC_API_KEY=sk-ant-YOUR-KEY  # Mac/Linux

python app.py
# Open http://localhost:5003
```

---

## Project Structure

```
postmortem-generator/
├── app.py                          # Flask server — 5 REST endpoints
├── engine/
│   ├── __init__.py
│   └── postmortem_engine.py        # Claude AI integration + sample data
├── templates/
│   └── dashboard.html              # Full single-page UI
├── requirements.txt
└── README.md
```

---

## API

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET`  | `/` | Dashboard |
| `POST` | `/api/generate` | Generate postmortem from text |
| `GET`  | `/api/reports` | List all reports |
| `GET`  | `/api/reports/:id` | Get single report |
| `GET`  | `/api/samples` | Get sample conversations |
| `GET`  | `/api/health` | API key status |

### Generate via API
```bash
curl -X POST http://localhost:5003/api/generate \
  -H "Content-Type: application/json" \
  -d '{
    "source_type": "slack",
    "text": "[09:42] sarah: We are seeing 500s on billing..."
  }'
```

---

## License
MIT
