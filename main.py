
import os
import json
import urllib.request
import urllib.parse
from datetime import datetime
from zoneinfo import ZoneInfo

FOOTBALL_API = "https://v3.football.api-sports.io"
GEMINI_MODEL = "gemini-3.5-flash-lite"


def get_fixtures():
    api_key = os.environ.get("FOOTBALL_API_KEY")
    if not api_key:
        raise ValueError("FOOTBALL_API_KEY haijawekwa")

    today = datetime.now(ZoneInfo("Africa/Dar_es_Salaam"))
    params = urllib.parse.urlencode({
        "date": today.strftime("%Y-%m-%d"),
        "timezone": "Africa/Dar_es_Salaam"
    })

    request = urllib.request.Request(
        f"{FOOTBALL_API}/fixtures?{params}",
        headers={"x-apisports-key": api_key}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))

    if data.get("errors"):
        raise RuntimeError(f"Football API error: {data['errors']}")

    return data.get("response", [])[:10]


def analyze_matches(matches):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY haijawekwa")

    if not matches:
        return "Hakuna mechi zilizopatikana leo."

    prompt = """
You are a careful football data analyst.

Analyze the following football fixtures using ONLY the supplied data.

For each match:
1. Identify the teams and league.
2. State what information is available.
3. Explain what additional statistics are missing.
4. Do not invent form, injuries, odds or team statistics.
5. Do not guarantee a result.
6. Give PASS if the evidence is insufficient.
7. Never present guesses as verified facts.

Return a clear report in Swahili.

Fixtures:
""" + json.dumps(matches, ensure_ascii=False)

    body = json.dumps({
        "contents": [{
            "parts": [{"text": prompt}]
        }]
    }).encode("utf-8")

    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key
        },
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.loads(response.read().decode("utf-8"))

    return result["candidates"][0]["content"]["parts"][0]["text"]


def main():
    print("Football AI inaanza...")

    matches = get_fixtures()
    print(f"Mechi zilizopatikana: {len(matches)}")

    report = analyze_matches(matches)

    with open("report.md", "w", encoding="utf-8") as file:
        file.write("# Football AI Daily Report\n\n")
        file.write(report)

    print("Ripoti imetengenezwa: report.md")


if __name__ == "__main__":
    main()
