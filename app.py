"""
Postmortem Generator — Flask API (NVIDIA NIM backend)
"""

import os
import json
import uuid
from flask import Flask, render_template, jsonify, request
from engine.postmortem_engine import parse_and_generate, get_samples

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

_reports = {}


@app.route("/")
def index():
    return render_template("dashboard.html")


@app.route("/api/samples")
def samples():
    return jsonify(get_samples())


@app.route("/api/generate", methods=["POST"])
def generate():
    if request.is_json:
        data        = request.get_json(silent=True) or {}
        text        = (data.get("text") or "").strip()
        source_type = data.get("source_type", "slack")
    else:
        text        = (request.form.get("text") or "").strip()
        source_type = request.form.get("source_type", "slack")
        f           = request.files.get("file")
        if f and not text:
            text = f.read().decode("utf-8", errors="replace").strip()

    if not text:
        return jsonify({"error": "No text provided — paste a conversation first"}), 400
    if len(text) < 50:
        return jsonify({"error": "Text too short — paste the full conversation"}), 400

    try:
        postmortem = parse_and_generate(text, source_type)
    except Exception as e:
        err = str(e)
        print(f"[generate] ERROR: {err}")
        return jsonify({"error": err}), 500

    report_id = str(uuid.uuid4())[:8].upper()
    _reports[report_id] = {
        "id":          report_id,
        "postmortem":  postmortem,
        "source_type": source_type,
        "created_at":  __import__("datetime").datetime.utcnow().isoformat(),
    }
    return jsonify({"report_id": report_id, "postmortem": postmortem})


@app.route("/api/reports")
def list_reports():
    return jsonify(list(reversed(list(_reports.values()))))


@app.route("/api/reports/<report_id>")
def get_report(report_id):
    r = _reports.get(report_id.upper())
    if not r:
        return jsonify({"error": "Not found"}), 404
    return jsonify(r)


@app.route("/api/health")
def health():
    key     = os.environ.get("NVIDIA_API_KEY", "").strip()
    has_key = bool(key)
    return jsonify({
        "status":      "ok",
        "api_key_set": has_key,
        "key_preview": (key[:12] + "...") if has_key else "NOT SET",
        "key_valid":   key.startswith("nvapi-"),
        "provider":    "NVIDIA NIM (llama-3.3-70b-instruct)",
    })


@app.route("/api/test-key")
def test_key():
    """Test if the NVIDIA API key works."""
    import requests as req
    key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not key:
        return jsonify({"ok": False, "error": "NVIDIA_API_KEY not set. Run: set NVIDIA_API_KEY=nvapi-..."})
    if not key.startswith("nvapi-"):
        return jsonify({"ok": False, "error": f"Key looks wrong: {key[:15]}... — NVIDIA keys start with nvapi-"})
    try:
        r = req.post(
            "https://integrate.api.nvidia.com/v1/chat/completions",
            json={
                "model":      "meta/llama-3.3-70b-instruct",
                "messages":   [{"role": "user", "content": "Say OK"}],
                "max_tokens": 5,
            },
            headers={
                "Content-Type":  "application/json",
                "Authorization": f"Bearer {key}",
            },
            timeout=15,
        )
        if r.ok:
            return jsonify({"ok": True, "message": "NVIDIA API key works! You are ready to generate postmortems."})
        else:
            return jsonify({"ok": False, "error": f"API returned {r.status_code}: {r.text[:300]}"})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)})


if __name__ == "__main__":
    app.run(debug=False, port=5003, threaded=True)
