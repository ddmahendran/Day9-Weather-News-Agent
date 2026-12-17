#!/usr/bin/env python3
"""Daily Coimbatore weather + international/India headlines emailed to the owner."""
from __future__ import annotations

import os
import smtplib
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from email.message import EmailMessage
from email.utils import parsedate_to_datetime
from html import escape, unescape
from zoneinfo import ZoneInfo

import requests

CITY = "Coimbatore"
COUNTRY = "India"
TIMEZONE = "Asia/Kolkata"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
NEWS_FEEDS = {
    "International": "https://news.google.com/rss/search?q=world+when:1d&hl=en-US&gl=US&ceid=US:en",
    "India": "https://news.google.com/rss/search?q=India+when:1d&hl=en-IN&gl=IN&ceid=IN:en",
}
TIMEOUT = (10, 25)
USER_AGENT = "Day9-Weather-News-Agent/1.0"

WEATHER_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog", 51: "Light drizzle", 53: "Drizzle",
    55: "Dense drizzle", 56: "Freezing drizzle", 57: "Dense freezing drizzle",
    61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain", 66: "Freezing rain",
    67: "Heavy freezing rain", 71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow",
    77: "Snow grains", 80: "Slight rain showers", 81: "Moderate rain showers",
    82: "Violent rain showers", 85: "Slight snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with slight hail", 99: "Thunderstorm with heavy hail",
}


def session() -> requests.Session:
    client = requests.Session()
    client.headers.update({"User-Agent": USER_AGENT})
    return client


def get_weather(client: requests.Session) -> dict:
    geo = client.get(GEOCODING_URL, params={"name": CITY, "count": 10, "language": "en", "format": "json"}, timeout=TIMEOUT)
    geo.raise_for_status()
    places = geo.json().get("results", [])
    place = next((p for p in places if p.get("country_code") == "IN" and p.get("name", "").casefold() == CITY.casefold()), None)
    if not place:
        raise RuntimeError(f"Could not find {CITY}, {COUNTRY} in Open-Meteo geocoding results.")

    params = {
        "latitude": place["latitude"], "longitude": place["longitude"],
        "timezone": place.get("timezone", TIMEZONE), "forecast_days": 1,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,rain,weather_code,cloud_cover,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
    }
    response = client.get(WEATHER_URL, params=params, timeout=TIMEOUT)
    response.raise_for_status()
    data = response.json()
    if "current" not in data or "daily" not in data:
        raise RuntimeError("Open-Meteo returned incomplete weather data.")
    return data


def weather_lines(data: dict) -> list[str]:
    current, daily = data["current"], data["daily"]
    code = current.get("weather_code")
    daily_code = (daily.get("weather_code") or [None])[0]

    def current_value(key: str, unit: str = "") -> str:
        value = current.get(key)
        return "Not available" if value is None else f"{value}{unit}"

    def daily_value(key: str, unit: str = "") -> str:
        values = daily.get(key) or []
        return "Not available" if not values or values[0] is None else f"{values[0]}{unit}"

    return [
        f"Weather — {CITY}, {COUNTRY}",
        f"Observation: {current.get('time', 'Not available')} ({data.get('timezone', TIMEZONE)})",
        f"Condition: {WEATHER_CODES.get(code, 'Not available')}",
        f"Temperature: {current_value('temperature_2m', ' °C')}",
        f"Feels like: {current_value('apparent_temperature', ' °C')}",
        f"Humidity: {current_value('relative_humidity_2m', '%')}",
        f"Rain: {current_value('rain', ' mm')}",
        f"Precipitation: {current_value('precipitation', ' mm')}",
        f"Wind speed: {current_value('wind_speed_10m', ' km/h')}",
        f"Cloud cover: {current_value('cloud_cover', '%')}",
        f"Today's minimum: {daily_value('temperature_2m_min', ' °C')}",
        f"Today's maximum: {daily_value('temperature_2m_max', ' °C')}",
        f"Maximum rain probability: {daily_value('precipitation_probability_max', '%')}",
        f"Daily condition: {WEATHER_CODES.get(daily_code, 'Not available')}",
        "Source: Open-Meteo (https://open-meteo.com/)",
    ]


def clean(value: str | None) -> str:
    return " ".join(unescape(value or "").split())


def get_headlines(client: requests.Session, feed_url: str) -> list[dict]:
    response = client.get(feed_url, timeout=TIMEOUT)
    response.raise_for_status()
    root = ET.fromstring(response.content)
    channel = root.find("channel")
    if channel is None:
        return []
    found: list[dict] = []
    seen: set[str] = set()
    for item in channel.findall("item"):
        title = clean(item.findtext("title"))
        link = clean(item.findtext("link"))
        source_node = item.find("source")
        source = clean(source_node.text if source_node is not None else "") or "News source"
        pub_date = clean(item.findtext("pubDate"))
        if not title or not link or title.casefold() in seen:
            continue
        seen.add(title.casefold())
        try:
            published = parsedate_to_datetime(pub_date).astimezone(ZoneInfo(TIMEZONE)).strftime("%d %b %Y, %I:%M %p IST")
        except (TypeError, ValueError, OverflowError):
            published = pub_date or "Publication time unavailable"
        found.append({"title": title, "link": link, "source": source, "published": published})
        if len(found) == 2:
            break
    return found


def build_report(weather: list[str] | None, headlines: dict[str, list[dict]], errors: list[str]) -> tuple[str, str]:
    now = datetime.now(ZoneInfo(TIMEZONE)).strftime("%A, %d %B %Y at %I:%M %p %Z")
    plain = ["DAILY WEATHER & NEWS REPORT", f"Generated: {now}", ""]
    html_parts = ["<h2>Daily Weather &amp; News Report</h2>", f"<p><b>Generated:</b> {escape(now)}</p>"]

    plain.append("WEATHER")
    html_parts.append("<h3>Weather</h3>")
    if weather:
        plain.extend(weather)
        html_parts.append("<ul>" + "".join(f"<li>{escape(line)}</li>" for line in weather) + "</ul>")
    else:
        plain.append("Weather data could not be retrieved.")
        html_parts.append("<p>Weather data could not be retrieved.</p>")

    for region in ("International", "India"):
        plain.extend(["", f"{region.upper()} NEWS — TOP 2"])
        html_parts.append(f"<h3>{escape(region)} News — Top 2</h3><ol>")
        entries = headlines.get(region, [])
        if not entries:
            plain.append("No headlines available from this feed.")
            html_parts.append("<li>No headlines available from this feed.</li>")
        for entry in entries:
            plain.extend([f"- {entry['title']}", f"  Source: {entry['source']}", f"  Published: {entry['published']}", f"  Link: {entry['link']}"])
            html_parts.append(
                f"<li><a href=\"{escape(entry['link'], quote=True)}\">{escape(entry['title'])}</a>"
                f"<br>Source: {escape(entry['source'])} | Published: {escape(entry['published'])}</li>"
            )
        html_parts.append("</ol>")

    if errors:
        plain.extend(["", "NOTES"] + [f"- {e}" for e in errors])
        html_parts.append("<h3>Notes</h3><ul>" + "".join(f"<li>{escape(e)}</li>" for e in errors) + "</ul>")
    plain.extend(["", "Weather source: Open-Meteo. News source: Google News RSS."])
    html_parts.append("<p><small>Weather source: Open-Meteo. News source: Google News RSS. Headlines belong to their publishers.</small></p>")
    return "\n".join(plain), "<!doctype html><html><body>" + "".join(html_parts) + "</body></html>"


def send_email(plain_body: str, html_body: str) -> None:
    gmail_address = os.environ.get("GMAIL_ADDRESS", "").strip()
    app_password = os.environ.get("GMAIL_APP_PASSWORD", "").replace(" ", "").strip()
    if not gmail_address or not app_password:
        raise RuntimeError("Missing GMAIL_ADDRESS or GMAIL_APP_PASSWORD environment variable. Configure them in GitHub Secrets.")

    message = EmailMessage()
    message["Subject"] = f"Daily Weather & News Report - Coimbatore - {datetime.now(ZoneInfo(TIMEZONE)).strftime('%d %b %Y')}"
    message["From"] = gmail_address
    message["To"] = gmail_address  # Send to your own email for the first test.
    message.set_content(plain_body)
    message.add_alternative(html_body, subtype="html")

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
        smtp.login(gmail_address, app_password)
        smtp.send_message(message)
    print(f"Report email sent successfully to {gmail_address}.")


def write_github_summary(plain_body: str) -> None:
    summary_path = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write("## Daily Weather & News Report\n\n")
            summary.write(plain_body + "\n")


def main() -> int:
    client = session()
    errors: list[str] = []
    weather: list[str] | None = None
    headlines: dict[str, list[dict]] = {}

    try:
        weather = weather_lines(get_weather(client))
        print("Weather retrieved successfully.")
    except (requests.RequestException, ET.ParseError, ValueError, KeyError, RuntimeError) as exc:
        errors.append(f"Weather retrieval failed: {type(exc).__name__}: {exc}")
        print(errors[-1], file=sys.stderr)

    for region, feed_url in NEWS_FEEDS.items():
        try:
            headlines[region] = get_headlines(client, feed_url)
            print(f"Retrieved {len(headlines[region])} {region.lower()} headlines.")
        except (requests.RequestException, ET.ParseError, ValueError) as exc:
            headlines[region] = []
            errors.append(f"{region} news retrieval failed: {type(exc).__name__}: {exc}")
            print(errors[-1], file=sys.stderr)

    if weather is None and not any(headlines.values()):
        print("All data sources failed; no email will be sent.", file=sys.stderr)
        return 1

    plain_body, html_body = build_report(weather, headlines, errors)
    print(plain_body)
    write_github_summary(plain_body)
    try:
        send_email(plain_body, html_body)
    except (smtplib.SMTPException, OSError, RuntimeError) as exc:
        print(f"Email sending failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
