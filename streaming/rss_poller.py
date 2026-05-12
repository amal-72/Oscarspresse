import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import time
import hashlib
import feedparser
from datetime import datetime

from silver.clean import run_silver
from gold.compute_oscars import run_gold
from scraper.minio_client import save_bronze, load_bronze_week

# Flux RSS des sources marocaines
RSS_FEEDS = {
    "hespress": "https://hespress.com/feed",
    "le360":    "https://fr.le360.ma/rss.xml",
    "medias24": "https://medias24.com/feed",
}

POLL_INTERVAL = 60  # secondes entre chaque verification
seen_ids = set()    # articles deja traites (en memoire)


def article_id(entry) -> str:
    """Genere un ID unique par article."""
    raw = (entry.get("link") or entry.get("title") or "")
    return hashlib.md5(raw.encode()).hexdigest()


def parse_feed(source: str, url: str) -> list:
    """Parse un flux RSS et retourne les nouveaux articles."""
    try:
        feed = feedparser.parse(url)
        articles = []
        for entry in feed.entries:
            aid = article_id(entry)
            if aid in seen_ids:
                continue
            seen_ids.add(aid)
            articles.append({
                "id":        aid,
                "titre":     entry.get("title", ""),
                "url":       entry.get("link", ""),
                "contenu":   entry.get("summary", ""),
                "source":    source,
                "categorie": entry.get("tags", [{}])[0].get("term", "general") if entry.get("tags") else "general",
                "date":      entry.get("published", datetime.utcnow().isoformat()),
                "langue":    "",
            })
        return articles
    except Exception as e:
        print(f"[RSS] Erreur {source} : {e}")
        return []


def process_articles(articles: list):
    """Bronze -> Silver -> Gold pour une liste d'articles."""
    if not articles:
        return

    # --- Bronze ---
    existing = load_bronze_week() or []
    merged = existing + articles
    # Deduplique par URL avant de sauvegarder
    seen_urls = set()
    unique = []
    for a in merged:
        if a.get("url") not in seen_urls:
            seen_urls.add(a.get("url"))
            unique.append(a)
    save_bronze(unique, articles[0].get("source", "rss"))
    print(f"[RSS] Bronze : +{len(articles)} articles (total {len(unique)})")

    # --- Silver ---
    run_silver()

    # --- Gold ---
    run_gold()
    print(f"[RSS] Gold   : Oscars recalcules")


def run():
    print(f"[RSS] Demarrage du poller — intervalle {POLL_INTERVAL}s")
    print(f"[RSS] Sources : {list(RSS_FEEDS.keys())}\n")

    while True:
        print(f"[RSS] Poll — {datetime.utcnow().strftime('%H:%M:%S')}")
        all_new = []
        for source, url in RSS_FEEDS.items():
            nouveaux = parse_feed(source, url)
            if nouveaux:
                print(f"[RSS] {source} : {len(nouveaux)} nouveaux articles")
                all_new.extend(nouveaux)
            else:
                print(f"[RSS] {source} : rien de nouveau")

        if all_new:
            process_articles(all_new)

        print(f"[RSS] Prochain poll dans {POLL_INTERVAL}s...\n")
        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    run()