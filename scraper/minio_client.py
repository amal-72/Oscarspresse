from minio import Minio
import json, io, os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

client = Minio(
    os.getenv("MINIO_HOST", "localhost:9000"),
    access_key=os.getenv("MINIO_USER", "minioadmin"),
    secret_key=os.getenv("MINIO_PASS", "minioadmin123"),
    secure=False
)
BUCKET = "presse-oscars"

def save_bronze(articles, source):
    semaine = datetime.utcnow().strftime("%Y-%W")
    data = json.dumps(articles, ensure_ascii=False).encode("utf-8")
    key = f"bronze/{source}/{semaine}.json"
    client.put_object(BUCKET, key, io.BytesIO(data), len(data),
                      content_type="application/json")
    print(f"[Bronze] {source} -> {len(articles)} articles sauvegardes")
    return key

def load_bronze_week(semaine=None):
    if not semaine:
        semaine = datetime.utcnow().strftime("%Y-%W")
    all_articles = []
    for source in ["hespress", "le360", "medias24"]:
        key = f"bronze/{source}/{semaine}.json"
        try:
            resp = client.get_object(BUCKET, key)
            all_articles += json.loads(resp.read())
        except Exception as e:
            print(f"[Bronze] {source} introuvable : {e}")
    return all_articles