import os
from bs4 import BeautifulSoup, NavigableString, Tag
from playwright.sync_api import sync_playwright
from notion_client import Client
from dotenv import load_dotenv
import config

load_dotenv()

notion_key = os.getenv("NOTION_KEY", config.NOTION_KEY)
db_id = os.getenv("DB_ID", config.DB_ID)

notion = Client(auth=notion_key)
database_id = db_id

def get_jobs_from_linkedin(query="Frontend Developer", location="Germany"):
    jobs = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # headless=False for debugging
        context = browser.new_context(
            storage_state={
                "cookies": [{
                    "name": "li_at",
                    "value": "AQEDAR8If6YAo0jpAAABl8ue8qIAAAGYMo5v400AsLAFPuYNbrE5bbX3pVWkO8i5w_tUlXVyKkS_3v8dEbI4OobmskvgLGf0DfIqpvW-vUUxwIH2t3LLZnB9MHwL0zDPooDiQBbrLL0Tfw2XKojCU6r7",
                    "domain": ".linkedin.com",
                    "path": "/",
                    "httpOnly": True,
                    "secure": True,
                    "sameSite": "None"
                }]
            }
        )
        page = context.new_page()
        search_url = f"https://www.linkedin.com/jobs/search/?keywords={query}&location={location}"
        page.goto(search_url)
        page.wait_for_timeout(6000)
        soup = BeautifulSoup(page.content(), "html.parser")
        listings = soup.find_all("li", {"class": "scaffold-layout__list-item"})
        if not listings:
            print("No job listings found. Please check your query or location.")
            return jobs
        
        for li in listings[:1]:
            try:
                link = "https://www.linkedin.com" + li.find("a")["href"]

                # Navigate to the job page using the same page instance
                page.goto(link)
                page.wait_for_timeout(5000)

                # Now get content from the same page
                sub_html = page.content()
                sub_soup = BeautifulSoup(sub_html, "html.parser")

                div = sub_soup.find("div", {"class": "job-view-layout jobs-details"})

                title = div.find("div", {"class": "job-details-jobs-unified-top-card__company-name"}).find("a").get_text(strip=True)
                position = div.find("div", { "class": "job-details-jobs-unified-top-card__job-title" }).find("h1").get_text(strip=True)
                icon = div.find("div", {"class": "ivm-image-view-model"}).find("img")

                jd = div.find("div", {"class": "jobs-description--is-truncated-poster"}).find("div", {"class": "jobs-box__html-content"})

                jobs.append(
                    {
                        "title": title, 
                        "link": link, 
                        "position": position,
                        "icon": icon["src"] if icon else None,
                        "jd": jd if jd else "No description available"
                    }
                )

            except Exception as e:
                print(f"❌ Error loading job page: {link}\n{e}")
                continue

        browser.close()
    return jobs

def add_to_notion(job):
    # 1. Create the page with properties
    response = notion.pages.create(
        parent={"database_id": database_id},
        properties={
            "Company": {
                "title": [{"text": {"content": job["title"]}}]
            },
            "Link": {
                "url": job["link"]
            },
            "Stage": {
                "status": {"name": "To apply"}
            },
            "Position": {
                "rich_text": [{"text": {"content": job["position"]}}]
            }
            # ⛔ Do not include JD here if you want it in the page body
        }
    )

    # 2. Get the new page ID
    page_id = response["id"]
    jd_blocks = html_to_notion_blocks(job["jd"])

    # Prepend heading
    jd_blocks.insert(0, {
        "object": "block",
        "type": "heading_2",
        "heading_2": {
            "rich_text": [{
                "type": "text",
                "text": {"content": "Job Description"}
            }]
        }
    })

    notion.blocks.children.append(
        block_id=page_id,
        children=jd_blocks[:100]  # Notion API allows max 100 blocks per request
    )

def to_string_any(data):
    try:
        return json.dumps(data, indent=2, ensure_ascii=False)
    except TypeError:
        return str(data)

def html_to_notion_blocks(html):
    if not isinstance(to_string_any(html), str):
        print("⚠️ JD is not a string")
        return []

    soup = BeautifulSoup(to_string_any(html), "html.parser")
    blocks = []

    def add_paragraph(text):
        if text and text.strip():
            blocks.append({
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": [{
                        "type": "text",
                        "text": {"content": text.strip()[:2000]}
                    }]
                }
            })

    def add_heading(text, level=2):
        if text and text.strip():
            blocks.append({
                "object": "block",
                "type": f"heading_{level}",
                f"heading_{level}": {
                    "rich_text": [{
                        "type": "text",
                        "text": {"content": text.strip()[:2000]}
                    }]
                }
            })

    def add_bullet(text):
        if text and text.strip():
            blocks.append({
                "object": "block",
                "type": "bulleted_list_item",
                "bulleted_list_item": {
                    "rich_text": [{
                        "type": "text",
                        "text": {"content": text.strip()[:2000]}
                    }]
                }
            })

    def walk_tree(element):
        for child in element.children:
            if isinstance(child, NavigableString):
                add_paragraph(str(child))
            elif isinstance(child, Tag):
                tag_name = child.name.lower()

                if tag_name in ["h1", "h2", "h3"]:
                    add_heading(child.get_text(), level=int(tag_name[1]))

                elif tag_name == "strong":
                    text = child.get_text()
                    if len(text.split()) <= 8:
                        add_heading(text)
                    else:
                        add_paragraph(text)

                elif tag_name == "p":
                    add_paragraph(child.get_text())

                elif tag_name == "ul":
                    for li in child.find_all("li", recursive=False):
                        add_bullet(li.get_text())

                elif tag_name == "li":
                    # In case <li> appears without <ul> (rare but possible)
                    add_bullet(child.get_text())

                elif tag_name in ["div", "span"]:
                    walk_tree(child)

    walk_tree(soup)
    return blocks

if __name__ == "__main__":
    jobs = get_jobs_from_linkedin()
    print(f"Found {len(jobs)} jobs.")
    for job in jobs:
        add_to_notion(job)
        print(f"Added job: {job['title']} to Notion.")  


# import os
# from notion_client import Client
# from dotenv import load_dotenv


# load_dotenv()

# notion = Client(auth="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")

# try:
#     db = notion.databases.retrieve("2383e05682fe805bb101ee06fe680cd3")
#     print("✅ Success! Connected to Notion Database.")
#     print(db["title"])
# except Exception as e:
#     print("❌ Error:", e)
