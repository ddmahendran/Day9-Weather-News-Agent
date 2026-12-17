# Daily Weather and News Agent

## Project Overview

The Daily Weather and News Agent is a Python-based automation project that collects daily weather information and the latest news headlines, generates a report, and sends it to Gmail automatically using GitHub Actions.

The project is configured to run daily at 8:00 AM IST.

## Features

- Fetches current weather information for Coimbatore, India.
- Retrieves the top 2 international news headlines.
- Retrieves the top 2 Indian news headlines.
- Generates a daily weather and news report.
- Sends the report to Gmail automatically.
- Supports scheduled execution using GitHub Actions.
- No paid weather or news API keys required.

## Technologies Used

- Python
- Open-Meteo API
- Google News RSS
- Gmail SMTP
- GitHub
- GitHub Actions
- YAML

## Project Structure

```text
Day9-Weather-News-Agent/
│
├── main.py
│
└── .github/
    └── workflows/
        └── weather_news.yml
```

## How It Works

1. GitHub Actions triggers the workflow according to the configured schedule.
2. The workflow sets up the Python environment.
3. The Python application fetches weather information from Open-Meteo.
4. It retrieves international and Indian news using Google News RSS.
5. The application prepares the daily report.
6. Gmail SMTP sends the report to the configured email address.

## Automation Schedule

- Frequency: Daily
- Time: 08:00 AM IST
- Platform: GitHub Actions

GitHub scheduled workflows may occasionally be delayed.

## Configuration

The application uses GitHub Repository Secrets for Gmail credentials:

- `GMAIL_ADDRESS`
- `GMAIL_APP_PASSWORD`

These credentials should never be committed directly to the repository.

## Data Sources

- Weather: https://open-meteo.com/
- News: Google News RSS

## Learning Outcomes

Through this project, I learned about:

- Python automation
- API integration
- RSS feed parsing
- Email automation using SMTP
- GitHub repository management
- GitHub Actions and YAML workflows
- Cron-based scheduling
- Secure environment variable management

## Author

Developed as part of my Generative AI Internship.

## License

This project is created for educational and internship purposes.
