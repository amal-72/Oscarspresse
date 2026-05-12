import pandas as pd
import subprocess
import json
import io
import os
import sys
from datetime import datetime, UTC
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scraper'))
from minio_client import client, BUCKET

CONTAINER = "oscars-presse-postgres-1"

def sql(query):
    result = subprocess.run(
        ["docker", "exec", "-i", CONTAINER,
         "psql", "-U", "oscars", "-d", "presse_oscars",
         "-t", "-c", query],
        capture_output=True, text=True, encoding="utf-8"
    )
    return result.stdout.strip()

def sql_file(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    result = subprocess.run(
        ["docker", "exec", "-i", CONTAINER,
         "psql", "-U", "oscars", "-d", "presse_oscars"],
        input=content,
        capture_output=True, text=True, encoding="utf-8"
    )
    return result.stdout.strip()

def load_silver():
    semaine = datetime.now(UTC).strftime("%Y-%W")
    key = f"silver/{semaine}.json"
    try:
        resp = client.get_object(BUCKET, key)
        df = pd.read_json(io.BytesIO(resp.read()), orient="records")
        print(f"[Gold] {len(df)} articles Silver charges")
        return df, semaine
    except Exception as e:
        print(f"[Gold] Erreur chargement Silver : {e}")
        return None, semaine

def insert_articles(df, semaine):
    print("[Gold] Insertion des articles...")
    ok = 0
    for _, row in df.iterrows():
        titre    = str(row.get("titre", "")).replace("'", "''")
        source   = str(row.get("source", "")).replace("'", "''")
        date     = str(row.get("date", datetime.now(UTC).isoformat()))
        categorie = str(row.get("categorie", "General")).replace("'", "''")
        url      = str(row.get("url", "")).replace("'", "''")
        langue   = str(row.get("langue", "unknown"))

        query = f"""
            INSERT INTO articles (titre, source, date, categorie, url, langue, semaine)
            VALUES ('{titre}', '{source}', '{date}', '{categorie}', '{url}', '{langue}', '{semaine}')
            ON CONFLICT (url) DO NOTHING;
        """
        sql(query)
        ok += 1
    print(f"[Gold] {ok} articles inseres")

def calculer_oscars(semaine):
    print("[Gold] Calcul des Oscars...")

    # Nettoyer les anciens oscars de cette semaine
    sql(f"DELETE FROM oscars WHERE semaine = '{semaine}';")

    # Oscar 1 : Media le plus prolifique
    r = sql(f"""
        SELECT source || '|' || COUNT(*) as nb
        FROM articles WHERE semaine = '{semaine}'
        GROUP BY source ORDER BY nb DESC LIMIT 1;
    """)
    if r and '|' in r:
        source, nb = r.strip().split('|')
        sql(f"INSERT INTO oscars (semaine, oscar_type, gagnant, valeur) VALUES ('{semaine}', 'Media le plus prolifique', '{source.strip()}', '{nb.strip()} articles');")
        print(f"[Oscar] Media le plus prolifique : {source.strip()} ({nb.strip()} articles)")

    # Oscar 2 : Titre le plus long
    r = sql(f"""
        SELECT source || '|' || LENGTH(titre)
        FROM articles WHERE semaine = '{semaine}'
        ORDER BY LENGTH(titre) DESC LIMIT 1;
    """)
    if r and '|' in r:
        source, lg = r.strip().split('|')
        sql(f"INSERT INTO oscars (semaine, oscar_type, gagnant, valeur) VALUES ('{semaine}', 'Titre le plus long', '{source.strip()}', '{lg.strip()} caracteres');")
        print(f"[Oscar] Titre le plus long : {source.strip()} ({lg.strip()} caracteres)")

    # Oscar 3 : Categorie dominante
    r = sql(f"""
        SELECT categorie || '|' || COUNT(*) as nb
        FROM articles WHERE semaine = '{semaine}'
        GROUP BY categorie ORDER BY nb DESC LIMIT 1;
    """)
    if r and '|' in r:
        cat, nb = r.strip().split('|')
        sql(f"INSERT INTO oscars (semaine, oscar_type, gagnant, valeur) VALUES ('{semaine}', 'Categorie dominante', '{cat.strip()}', '{nb.strip()} articles');")
        print(f"[Oscar] Categorie dominante : {cat.strip()} ({nb.strip()} articles)")


    # Sauvegarde aussi dans MinIO
    oscars = [
        {"semaine": semaine, "categorie": "media_prolifique",    "valeur": source.strip(), "score": nb.strip()},
        {"semaine": semaine, "categorie": "titre_long",          "valeur": source.strip(), "score": lg.strip()},
        {"semaine": semaine, "categorie": "categorie_dominante", "valeur": cat.strip(),    "score": nb.strip()},
    ]
    data = json.dumps(oscars, ensure_ascii=False).encode("utf-8")
    key  = f"gold/oscars_{semaine}.json"
    client.put_object(BUCKET, key, io.BytesIO(data), len(data), content_type="application/json")
    
    print("[Gold] Oscars calcules et sauvegardes")

def run_gold():
    print("[Gold] Debut...")
    df, semaine = load_silver()
    if df is None:
        return

    insert_articles(df, semaine)
    calculer_oscars(semaine)

    # Verifier le resultat
    r = sql(f"SELECT oscar_type || ' -> ' || gagnant || ' (' || valeur || ')' FROM oscars WHERE semaine = '{semaine}';")
    print("\n=== OSCARS DE LA SEMAINE ===")
    print(r)

if __name__ == "__main__":
    run_gold()