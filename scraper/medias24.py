import requests
from bs4 import BeautifulSoup
from datetime import datetime, UTC
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from minio_client import save_bronze

def scrape_medias24():
    url = "https://medias24.com/"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
    except Exception as e:
        print(f"[Medias24] Erreur connexion : {e}")
        return 0

    soup = BeautifulSoup(resp.text, "html.parser")
    articles = []

    for lien in soup.select("a.stretched-link[href]"):
        href = lien.get("href", "")
        if not href or len(href) < 10:
            continue

        parent = lien.find_parent()
        for _ in range(5):
            if parent is None:
                break
            titre = parent.select_one("a.font-stagB, a.font-stagM, a.font-merriweather, a.fw-bold, h2, h3, h4, h5")
            if titre and titre.get_text(strip=True):
                break
            parent = parent.find_parent()

        if not titre:
            continue

        titre_text = titre.get_text(strip=True)
        if not titre_text or len(titre_text) < 5:
            continue

        if href.startswith("/"):
            href = "https://medias24.com" + href

        cat_tag = None
        if parent:
            cat_tag = parent.select_one("a.text-danger, a.btn-danger, a.btn-warning, a.text-warning")

        articles.append({
            "titre":      titre_text,
            "url":        href,
            "date":       datetime.now(UTC).isoformat(),
            "categorie":  cat_tag.get_text(strip=True) if cat_tag else "General",
            "source":     "medias24",
            "scraped_at": datetime.now(UTC).isoformat()
        })

    articles = list({a["url"]: a for a in articles if a["url"]}.values())

    if articles:
        save_bronze(articles, "medias24")
    else:
        print("[Medias24] Aucun article trouve")

    return len(articles)

if __name__ == "__main__":
    n = scrape_medias24()
    print(f"[Medias24] Total : {n} articles")