"""
DAG Airflow : oscars_dag.py
Orchestration du pipeline oscars-presse
Schedulé chaque lundi à 6h00

Pour l'exécuter directement (sans Airflow UI) :
    py dags/oscars_dag.py
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# ─── Tâches du pipeline ───────────────────────────────────────────────────────

def task_scraping():
    print("\n[DAG] Tâche 1/4 — Scraping")
    from scraper.hespress import scrape_hespress
    scrape_hespress()
    print("[DAG] Scraping terminé ✓")

def task_silver():
    print("\n[DAG] Tâche 2/4 — Nettoyage Silver")
    from silver.clean import run_silver
    run_silver()
    print("[DAG] Silver terminé ✓")

def task_gold():
    print("\n[DAG] Tâche 3/4 — Calcul Oscars Gold")
    from gold.compute_oscars import run_gold
    run_gold()
    print("[DAG] Gold terminé ✓")

def task_quality():
    print("\n[DAG] Tâche 4/4 — Contrôle qualité")
    from quality.check_quality import run_quality
    run_quality()
    print("[DAG] Quality terminé ✓")

# ─── Définition du DAG Airflow (pour documentation / déploiement futur) ───────

try:
    from airflow import DAG
    from airflow.operators.python import PythonOperator
    from datetime import datetime, timedelta

    default_args = {
        "owner": "oscars-presse",
        "retries": 1,
        "retry_delay": timedelta(minutes=5),
    }

    with DAG(
        dag_id="oscars_presse_pipeline",
        default_args=default_args,
        description="Pipeline hebdomadaire oscars-presse",
        schedule="0 6 * * 1",
        start_date=datetime(2026, 1, 1),
        catchup=False,
        tags=["oscars", "presse", "maroc"],
    ) as dag:

        t1 = PythonOperator(task_id="scraping", python_callable=task_scraping)
        t2 = PythonOperator(task_id="silver",   python_callable=task_silver)
        t3 = PythonOperator(task_id="gold",     python_callable=task_gold)
        t4 = PythonOperator(task_id="quality",  python_callable=task_quality)

        t1 >> t2 >> t3 >> t4

except ImportError:
    pass

# ─── Mode simulation (exécution directe sur Windows) ─────────────────────────

if __name__ == "__main__":
    from datetime import datetime

    print("=" * 50)
    print("  OSCARS-PRESSE — Simulation du DAG Airflow")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 50)

    etapes = [
        ("Scraping", task_scraping),
        ("Silver",   task_silver),
        ("Gold",     task_gold),
        ("Quality",  task_quality),
    ]

    for nom, fn in etapes:
        try:
            fn()
        except Exception as e:
            print(f"[DAG] ERREUR dans {nom} : {e}")
            print("[DAG] Arrêt du pipeline")
            sys.exit(1)

    print("\n" + "=" * 50)
    print("  Pipeline terminé avec succès ✓")
    print("=" * 50)