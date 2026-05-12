import pandas as pd
import io, os, sys
from datetime import datetime, UTC
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scraper'))
from minio_client import client, BUCKET

def run_quality():
    semaine = datetime.now(UTC).strftime("%Y-%W")
    key = f"silver/{semaine}.json"

    try:
        resp = client.get_object(BUCKET, key)
        df = pd.read_json(io.BytesIO(resp.read()), orient="records")
    except Exception as e:
        print(f"[Quality] Erreur chargement : {e}")
        return

    print(f"[Quality] {len(df)} articles a verifier")
    errors = 0

    # Regle 1 : titre non vide
    titres_vides = df[df["titre"].isna() | (df["titre"].str.len() < 5)]
    if len(titres_vides) > 0:
        print(f"[Quality] ECHEC : {len(titres_vides)} titres vides ou trop courts")
        errors += 1
    else:
        print(f"[Quality] OK : tous les titres sont valides")

    # Regle 2 : source reconnue
    sources_valides = ["hespress", "le360", "medias24"]
    sources_invalides = df[~df["source"].isin(sources_valides)]
    if len(sources_invalides) > 0:
        print(f"[Quality] ECHEC : {len(sources_invalides)} sources inconnues")
        errors += 1
    else:
        print(f"[Quality] OK : toutes les sources sont reconnues")

    # Regle 3 : URL non vide
    urls_vides = df[df["url"].isna() | (df["url"].str.len() < 10)]
    if len(urls_vides) > 0:
        print(f"[Quality] ECHEC : {len(urls_vides)} URLs vides")
        errors += 1
    else:
        print(f"[Quality] OK : toutes les URLs sont presentes")

    # Regle 4 : langue detectee
    langue_inconnue = df[df["langue"] == "unknown"]
    if len(langue_inconnue) > 0:
        print(f"[Quality] AVERTISSEMENT : {len(langue_inconnue)} langues non detectees")
    else:
        print(f"[Quality] OK : toutes les langues sont detectees")

    # Resume
    print(f"\n[Quality] Resume semaine {semaine}")
    print(f"  Total articles : {len(df)}")
    print(f"  Sources : {df['source'].value_counts().to_dict()}")
    print(f"  Langues : {df['langue'].value_counts().to_dict()}")
    print(f"  Erreurs critiques : {errors}")

    if errors == 0:
        print("[Quality] SUCCES : donnees valides")
    else:
        print("[Quality] ECHEC : donnees invalides")

if __name__ == "__main__":
    run_quality()