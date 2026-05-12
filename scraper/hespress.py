import requests
from bs4 import BeautifulSoup
from datetime import datetime
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from minio_client import save_bronze

def scrape_hespress():
    url = "https://www.hespress.com/"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
    except Exception as e:
        print(f"[Hespress] Erreur connexion : {e}")
        return 0

    soup = BeautifulSoup(resp.text, "html.parser")
    articles = []

    for card in soup.select("div.card"):
        titre = card.select_one(".card-title, h2, h3")
        lien  = card.select_one("a[href]")
        date  = card.select_one("time")
        cat   = card.select_one(".card-details, [class*='category-']")

        if not titre or not lien:
            continue

        titre_text = titre.get_text(strip=True)
        if not titre_text or len(titre_text) < 5:
            continue

        categorie = "General"
        if cat:
            classes = cat.get("class", [])
            for c in classes:
                if c.startswith("category-"):
                    categorie = c.replace("category-", "").replace("-", " ").title()
                    break
            if categorie == "General":
                categorie = cat.get_text(strip=True) or "General"

        articles.append({
            "titre":      titre_text,
            "url":        lien.get("href", ""),
            "date":       date.get("datetime", datetime.utcnow().isoformat()) if date else datetime.utcnow().isoformat(),
            "categorie":  categorie,
            "source":     "hespress",
            "scraped_at": datetime.utcnow().isoformat()
        })

    if articles:
        save_bronze(articles, "hespress")
    else:
        print("[Hespress] Aucun article trouve")

    return len(articles)

if __name__ == "__main__":
    n = scrape_hespress()
    print(f"[Hespress] Total : {n} articles")