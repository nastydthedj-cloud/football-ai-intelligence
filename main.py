
import os
import json
import urllib.request
import urllib.parse
import urllib.error
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

BASE_URL = "https://v3.football.api-sports.io"
TIMEZONE = "Africa/Dar_es_Salaam"
GEMINI_MODEL = "gemini-2.5-flash"

# Nchi na ligi tunazotaka kuchunguza
TARGET_LEAGUES = {
    "England": [
        "Premier League", "Championship"
    ],
    "Italy": [
        "Serie A", "Serie B"
    ],
    "Spain": [
        "La Liga", "Segunda Division"
    ],
    "Germany": [
        "Bundesliga", "2. Bundesliga"
    ],
    "France": [
        "Ligue 1", "Ligue 2"
    ],
    "Netherlands": [
        "Eredivisie", "Eerste Divisie"
    ],
    "Portugal": [
        "Primeira Liga", "Liga Portugal 2"
    ],
    "Turkey": [
        "Super Lig", "1. Lig"
    ],
    "Brazil": [
        "Serie A", "Serie B"
    ],
    "Belgium": [
        "Belgian Pro League", "Challenger Pro League"
    ]
}


def normalize(value):
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(
        c for c in value if not unicodedata.combining(c)
    )
    return " ".join(value.lower().split())


def api_get(endpoint, params=None):
    key = os.environ.get("FOOTBALL_API_KEY")
    if not key:
        raise ValueError("FOOTBALL_API_KEY haijawekwa")

    query = urllib.parse.urlencode(params or {})
    url = f"{BASE_URL}/{endpoint}"

    if query:
        url += f"?{query}"

    request = urllib.request.Request(
        url,
        headers={"x-apisports-key": key}
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))

    if data.get("errors"):
        raise RuntimeError(str(data["errors"]))

    return data


def get_target_leagues(year):
    data = api_get("leagues", {"season": year})
    selected = {}

    for item in data.get("response", []):
        league = item.get("league", {})
        country = item.get("country", {}).get("name", "")
        name = normalize(league.get("name", ""))

        for target_country, names in TARGET_LEAGUES.items():
            if normalize(country) != normalize(target_country):
                continue

            if any(normalize(n) == name for n in names):
                selected[league["id"]] = {
                    "name": league.get("name"),
                    "country": country,
                    "id": league["id"]
                }

    return selected


def get_today_fixtures(now):
    data = api_get("fixtures", {
        "date": now.strftime("%Y-%m-%d"),
        "timezone": TIMEZONE
    })

    return data.get("response", [])


def get_odds(fixture_id):
    data = api_get("odds", {"fixture": fixture_id})
    results = []

    for item in data.get("response", []):
        for bookmaker in item.get("bookmakers", []):
            for bet in bookmaker.get("bets", []):
                for value in bet.get("values", []):
                    results.append({
                        "bookmaker": bookmaker.get("name"),
                        "market": bet.get("name"),
                        "selection": value.get("value"),
                        "odd": value.get("odd")
                    })

    return results


def collect_matches():
    now = datetime.now(ZoneInfo(TIMEZONE))

    leagues = get_target_leagues(now.year)
    fixtures = get_today_fixtures(now)

    candidates = []

    for match in fixtures:
        fixture = match.get("fixture", {})
        league = match.get("league", {})
        status = fixture.get("status", {}).get("short")

        if status != "NS":
            continue

        league_id = league.get("id")

        if league_id not in leagues:
            continue

        timestamp = fixture.get("timestamp")
        if not timestamp:
            continue

        kickoff = datetime.fromtimestamp(
            timestamp, tz=ZoneInfo(TIMEZONE)
        )

        hours_left = (
            kickoff - now
        ).total_seconds() / 3600

        if 3 <= hours_left <= 6:
            candidates.append(match)

    candidates.sort(
        key=lambda m: m["fixture"]["timestamp"]
    )

    approved_data = []

    # Tunachunguza hadi mechi 25 ili kutafuta
    # mechi 5-10 zenye odds zinazopatikana.
    for match in candidates[:25]:
        fixture_id = match["fixture"]["id"]

        try:
            odds = get_odds(fixture_id)
        except Exception as error:
            print(f"Odds hazikupatikana: {fixture_id}: {error}")
            continue

        if not odds:
            continue

        match["available_odds"] = odds
        approved_data.append(match)

        if len(approved_data) == 10:
            break

    return approved_data, len(candidates)


def analyze_matches(matches, candidate_count):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise ValueError("GEMINI_API_KEY haijawekwa")

    if not matches:
        return (
            "# Football AI Daily Report\n\n"
            "Hakuna mechi zilizokidhi masharti leo.\n"
            f"Mechi zilizokaguliwa: {candidate_count}\n"
            "Hakuna pick iliyotolewa."
        )

    prompt = """
Wewe ni Football AI Analyst na Risk Controller.

Chambua mechi zilizoletwa kwa kutumia taarifa zilizopo tu.

Kwa kila mechi:
1. Onyesha nchi, ligi na timu.
2. Onyesha muda wa kickoff kwa saa za Tanzania.
3. Onyesha bookmaker, market na odds zilizopo.
4. Tofautisha taarifa zilizothibitishwa na zinazokosekana.
5. Usibuni form, H2H, injuries, standings au statistics.
6. Usidai kuwa odds ni za Helabet.
7. Usichukulie odds kuwa probability ya kweli.
8. Usitoe uhakika wa ushindi.
9. Toa APPROVE, CAUTION au PASS.
10. Ikiwa ushahidi hautoshi, tumia PASS.

Muhimu:
Odds pekee hazitoshi kuthibitisha value.
Usitoe asilimia ya ushindi bila data inayoiunga mkono.
Lengo ni mechi 5 hadi 10, lakini usilazimishe picks.

Andika ripoti kwa Kiswahili.
Tumia headings na jedwali pale inapofaa.

DATA:
""" + json.dumps(matches, ensure_ascii=False)

    body = json.dumps({
        "contents": [{
            "parts": [{"text": prompt}]
        }]
    }).encode("utf-8")

    request = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        + GEMINI_MODEL + ":generateContent",
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": key
        },
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=60) as response:
        result = json.loads(response.read().decode("utf-8"))

    return result["candidates"][0]["content"]["parts"][0]["text"]


def main():
    print("Football AI Intelligence inaanza...")

    matches, candidate_count = collect_matches()

    print("Mechi zinazokidhi muda na ligi:", candidate_count)
    print("Mechi zenye odds:", len(matches))

    report = analyze_matches(matches, candidate_count)

    with open("report.md", "w", encoding="utf-8") as file:
        file.write(report)

    print("Ripoti imetengenezwa: report.md")


if __name__ == "__main__":
    main()
