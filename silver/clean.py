import pandas as pd
from langdetect import detect, DetectorFactory
from datetime import datetime, UTC
import sys, os, json, io

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scraper'))
from minio_client import load_bronze_week, client, BUCKET

DetectorFactory.seed = 42


def detect_lang(texte):
    try:
        return detect(str(texte))
    except:
        return "unknown"


def run_silver():
    print("[Silver] Chargement des articles Bronze...")
    articles = load_bronze_week()

    if not articles:
        print("[Silver] Aucun article Bronze trouve")
        return None

    print(f"[Silver] {len(articles)} articles bruts charges")
    df = pd.DataFrame(articles)

    # ── Colonnes manquantes ───────────────────────────────────────────────────
    if "categorie" not in df.columns:
        df["categorie"] = ""
    if "url" not in df.columns:
        df["url"] = ""
    if "titre" not in df.columns:
        df["titre"] = ""

    df["titre"] = df["titre"].fillna("").astype(str)
    df["url"]   = df["url"].fillna("").astype(str)

    # ── Nettoyage titres ──────────────────────────────────────────────────────
    avant = len(df)
    df = df[df["titre"].str.len() >= 15]          # supprime faux titres courts
    df = df[~df["titre"].str.isupper()]           # supprime SOCIETE, ECONOMIE...
    df = df.drop_duplicates(subset=["url"])
    df = df.drop_duplicates(subset=["source", "titre"])
    print(f"[Silver] Doublons / bruit supprimes : {avant - len(df)}")

    # ── Dates ─────────────────────────────────────────────────────────────────
   
    df["date"] = pd.to_datetime(df["date"], errors="coerce", utc=True)
    df["date"] = df["date"].fillna(pd.Timestamp.now(tz="UTC"))  # date par défaut si manquante
    df["date"] = df["date"].dt.strftime("%Y-%m-%dT%H:%M:%S")




    # ── Détection langue → garde FR uniquement ────────────────────────────────
    print("[Silver] Detection des langues...")
    df["langue"] = df["titre"].apply(detect_lang)

    print(f"[Silver] Langues avant filtre : {df['langue'].value_counts().to_dict()}")
    print(f"[Silver] Sources avant filtre : {df['source'].value_counts().to_dict()}")

    df = df[df["langue"].isin(["fr", "en"])]

    df["categorie"] = df["categorie"].apply(
    lambda x: "" if any("\u0600" <= c <= "\u06FF" for c in str(x)) else x
    )

    # ── Colonnes finales ──────────────────────────────────────────────────────
    df["semaine"] = datetime.now(UTC).strftime("%Y-%W")
    df = df[["titre", "source", "date", "categorie", "url", "langue", "semaine"]]

    # ── Sauvegarde MinIO ──────────────────────────────────────────────────────
    semaine = datetime.now(UTC).strftime("%Y-%W")
    data = df.to_json(orient="records", force_ascii=False).encode("utf-8")
    key  = f"silver/{semaine}.json"
    client.put_object(BUCKET, key, io.BytesIO(data), len(data),
                      content_type="application/json")

    print(f"[Silver] {len(df)} articles propres sauvegardes -> {key}")
    print(f"[Silver] Langues detectees : {df['langue'].value_counts().to_dict()}")
    print(f"[Silver] Sources : {df['source'].value_counts().to_dict()}")
    return df


if __name__ == "__main__":
    run_silver()