import requests
from bs4 import BeautifulSoup
from datetime import datetime, UTC
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from minio_client import save_bronze

def scrape_le360():
    url = "https://fr.le360.ma/"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
    except Exception as e:
        print(f"[Le360] Erreur connexion : {e}")
        return 0

    soup = BeautifulSoup(resp.text, "html.parser")
    articles = []

    selectors = [
        "article.fil-dactualite-item",
        "article.list-item-simple",
        "article.simple-list-item-margins",
        "div.article-list-item",
    ]

    items = []
    for sel in selectors:
        items += soup.select(sel)

    for item in items:
        titre = item.select_one(".headline-text, .simple-list-headline-anchor, h2, h3, h4, a.text")
        lien  = item.select_one("a[href]")
        date  = item.select_one("time, .article-list-date")
        cat   = item.select_one(".category-link, a.category-link")

        if not titre or not lien:
            continue

        titre_text = titre.get_text(strip=True)
        if not titre_text or len(titre_text) < 5:
            continue

        href = lien.get("href", "")
        if href.startswith("/"):
            href = "https://fr.le360.ma" + href

        articles.append({
            "titre":      titre_text,
            "url":        href,
            "date":       date.get("datetime", datetime.now(UTC).isoformat()) if date else datetime.now(UTC).isoformat(),
            "categorie":  cat.get_text(strip=True) if cat else "General",
            "source":     "le360",
            "scraped_at": datetime.now(UTC).isoformat()
        })

    articles = list({a["url"]: a for a in articles if a["url"]}.values())

    if articles:
        save_bronze(articles, "le360")
    else:
        print("[Le360] Aucun article trouve")

    return len(articles)

if __name__ == "__main__":
    n = scrape_le360()
    print(f"[Le360] Total : {n} articles")