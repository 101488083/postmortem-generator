"""
Postmortem Engine — powered by NVIDIA NIM API (llama-3.3-70b-instruct)
Reads Slack exports or meeting transcripts and generates structured postmortems.
"""

import os
import re
import json
import requests

NVIDIA_API_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
MODEL          = "meta/llama-3.3-70b-instruct"

# ── Sample data ───────────────────────────────────────────────────────────────

SAMPLE_SLACK = """[09:42] sarah.chen: Hey team — we're getting a flood of 500s on /api/billing. Error rate is 23% and climbing fast. Paging everyone now.
[09:43] dev-ops-bot: ALERT FIRED — HighErrorRate on billing-service. p99=4200ms, error_rate=23%, threshold=5%
[09:43] james.murphy: On it. Pulling logs now
[09:44] sarah.chen: Looks like it started right after the 09:38 deploy. deploy v2.4.1 went out then.
[09:44] james.murphy: Confirmed — seeing NullPointerException in DataProcessor.process() line 142. Matches the new code in v2.4.1
[09:45] priya.sharma: Customers are calling in. Billing page is completely broken. This is affecting all enterprise accounts.
[09:46] james.murphy: Rolling back to v2.4.0 now
[09:47] james.murphy: Rollback complete. Watching error rate...
[09:48] sarah.chen: Error rate dropping — down to 8%... 4%... 1.2%. We're good.
[09:49] priya.sharma: Billing page confirmed working. Customer support notified.
[09:49] sarah.chen: Nice work team. Root cause was the new DataProcessor changes in v2.4.1 — missing null check.
[09:50] james.murphy: We need better integration tests for the billing pipeline. That null case should have been caught.
[09:51] sarah.chen: Action items: 1) Add null check fix to v2.4.2 2) Write integration tests for DataProcessor 3) Review deploy checklist"""

SAMPLE_MEETING = """Meeting: Incident Review — API Outage April 19
Attendees: Sarah Chen (SRE Lead), James Murphy (Backend), Priya Sharma (Customer Success), Alex Torres (DevOps)

Sarah: Okay let's walk through what happened. At 9:42am we started seeing the error rate spike on billing-service.

James: So the deploy went out at 9:38. It was the DataProcessor refactor. There was a missing null check when the account object doesn't have a billing_address field. Legacy accounts triggered a NullPointerException.

Sarah: And we didn't catch it in staging because?

James: Staging doesn't have legacy account test data. All our test accounts were created after we made billing_address required.

Priya: From customer impact — we had 47 enterprise accounts unable to access billing for about 7 minutes. Three of them called in. We offered service credits.

Alex: The rollback was clean. Once James triggered it the error rate was back to baseline within 90 seconds.

Sarah: Action items — James you're taking the null check fix in v2.4.2. Alex can you add legacy account fixtures to staging? I'll update the deployment checklist to include a billing smoke test.

James: I'll also write the integration test suite for DataProcessor edge cases."""


def parse_and_generate(text: str, source_type: str) -> dict:
    """
    Takes raw Slack or meeting text, calls NVIDIA NIM API,
    returns structured postmortem dict.
    """
    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not api_key:
        raise ValueError(
            "NVIDIA_API_KEY environment variable is not set. "
            "Run: set NVIDIA_API_KEY=nvapi-YOUR-KEY then restart python app.py"
        )

    src_label = "Slack conversation" if source_type == "slack" else "meeting transcript"

    prompt = f"""You are a senior SRE engineer specialising in blameless postmortems.
You have been given a {src_label} about a production incident.
Read it carefully and generate a complete blameless postmortem.

=== {src_label.upper()} ===
{text}

=== INSTRUCTIONS ===
Extract all incident details and return ONLY a valid JSON object with these exact keys.
Never leave a field empty — infer reasonable values where needed.

{{
  "title": "Short descriptive incident title",
  "severity": "SEV1 or SEV2 or SEV3",
  "affected_service": "name of the broken service or system",
  "incident_date": "date of the incident",
  "duration": "how long the incident lasted",
  "detected_by": "how was it detected — alert, customer report, etc.",
  "executive_summary": "2-3 sentences summarising the incident for non-technical leadership",
  "timeline": [
    {{"time": "HH:MM", "event": "what happened", "actor": "who did it"}}
  ],
  "root_cause": "Technical explanation of the root cause — be specific",
  "contributing_factors": [
    "specific systemic factor 1",
    "factor 2",
    "factor 3"
  ],
  "impact": {{
    "users_affected": "number or description",
    "services_affected": ["list of services"],
    "data_loss": "none or possible or confirmed",
    "customer_facing": true
  }},
  "what_went_well": [
    "specific thing that worked well",
    "another positive"
  ],
  "what_went_poorly": [
    "specific gap in process or tooling",
    "another gap"
  ],
  "action_items": [
    {{"id": "AI-1", "priority": "P1", "action": "specific action", "owner": "team or person", "due": "timeframe"}},
    {{"id": "AI-2", "priority": "P2", "action": "another action", "owner": "team", "due": "timeframe"}},
    {{"id": "AI-3", "priority": "P2", "action": "monitoring improvement", "owner": "SRE Team", "due": "1 week"}},
    {{"id": "AI-4", "priority": "P3", "action": "longer term fix", "owner": "Engineering", "due": "1 month"}}
  ],
  "lessons_learned": "2-3 sentences on the key lesson for the engineering team",
  "detection_gap": "Was detection fast enough? What would have made it faster?",
  "participants": ["name1", "name2"]
}}

IMPORTANT: Return ONLY the JSON object. No explanation, no markdown fences, no preamble."""

    response = requests.post(
        NVIDIA_API_URL,
        json={
            "model":       MODEL,
            "messages":    [{"role": "user", "content": prompt}],
            "max_tokens":  2000,
            "temperature": 0.2,
        },
        headers={
            "Content-Type":  "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        timeout=60,
    )

    if not response.ok:
        raise ValueError(
            f"NVIDIA API error {response.status_code}: {response.text[:400]}"
        )

    data = response.json()

    # Extract text from response
    try:
        raw = data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError) as e:
        raise ValueError(f"Unexpected API response format: {data}")

    # Parse JSON — strip markdown fences if model added them
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$",          "", raw)
    raw = raw.strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Try to extract JSON object from response
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            return json.loads(match.group())
        raise ValueError(
            "AI did not return valid JSON. "
            "Try again or use a shorter conversation."
        )


def get_samples():
    return {"slack": SAMPLE_SLACK, "meeting": SAMPLE_MEETING}
