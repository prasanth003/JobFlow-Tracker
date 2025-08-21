# Notion Job Hunt Automation

This project automatically scrapes job postings from job boards (e.g., LinkedIn) and adds them to your Notion job tracker.

## Features
- Scrapes jobs daily
- Filters by keywords/location
- Adds results to Notion in "To apply" status

## Setup

1. Clone the repo:
```bash
git clone https://github.com/your-username/notion-job-hunt-automation.git
cd notion-job-hunt-automation
```

2. Install dependencies:
```bash
pip install -r requirements.txt
playwright install
```

3. Set up `.env` file:
```env
NOTION_TOKEN=your_notion_secret
NOTION_DATABASE_ID=your_notion_database_id
```

4. Run the script:
```bash
python main.py
```

5. (Optional) Add to crontab or use GitHub Actions for daily automation.

## Author
Built with 💼 by ChatGPT + You