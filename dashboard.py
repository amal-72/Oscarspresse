"""
Dashboard Streamlit — Oscars Presse Maroc
Lit les données depuis MinIO (Bronze/Silver/Gold) — pas de PostgreSQL requis.
Lancer avec : streamlit run dashboard.py
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import json
from datetime import datetime

# ─── Config page ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Oscars Presse Maroc",
    page_icon="🏆",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
    .metric-card {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
        border: 1px solid #0f3460;
        border-radius: 12px;
        padding: 20px;
        text-align: center;
        color: white;
    }
    .oscar-card {
        background: linear-gradient(135deg, #0f3460 0%, #533483 100%);
        border-radius: 12px;
        padding: 20px;
        color: white;
        margin-bottom: 10px;
    }
    .status-ok { color: #00e676; font-weight: bold; }
    .status-warn { color: #ff9800; font-weight: bold; }
</style>
""", unsafe_allow_html=True)

# ─── Chargement des données depuis MinIO ─────────────────────────────────────

@st.cache_data(ttl=30)
def load_from_minio():
    """Charge Silver et Gold depuis MinIO via minio_client."""
    try:
        from scraper.minio_client import client, BUCKET

        silver_articles = []
        gold_oscars = []

        # Lister tous les objets Silver
        objects = list(client.list_objects(BUCKET, prefix="silver/"))
        for obj in objects:
            try:
                resp = client.get_object(BUCKET, obj.object_name)
                data = json.loads(resp.read().decode("utf-8"))
                if isinstance(data, list):
                    for item in data:
                        item["_semaine"] = obj.object_name.replace("silver/", "").replace(".json", "")
                    silver_articles.extend(data)
            except Exception:
                pass

        # Lister tous les objets Gold (oscars)
        try:
            gold_objects = list(client.list_objects(BUCKET, prefix="gold/"))
            for obj in gold_objects:
                try:
                    resp = client.get_object(BUCKET, obj.object_name)
                    data = json.loads(resp.read().decode("utf-8"))
                    if isinstance(data, list):
                        semaine = obj.object_name.replace("gold/oscars_", "").replace(".json", "")
                        for item in data:
                            item["semaine"] = semaine
                        gold_oscars.extend(data)
                    elif isinstance(data, dict):
                        semaine = obj.object_name.replace("gold/oscars_", "").replace(".json", "")
                        data["semaine"] = semaine
                        gold_oscars.append(data)
                except Exception:
                    pass
        except Exception:
            pass

        df_silver = pd.DataFrame(silver_articles) if silver_articles else pd.DataFrame()
        df_gold   = pd.DataFrame(gold_oscars)     if gold_oscars     else pd.DataFrame()
        return df_silver, df_gold, None

    except Exception as e:
        return pd.DataFrame(), pd.DataFrame(), str(e)


@st.cache_data(ttl=30)
def load_bronze_list():
    """Charge la liste des semaines Bronze disponibles."""
    try:
        from scraper.minio_client import client, BUCKET
        objects = list(client.list_objects(BUCKET, prefix="bronze/"))
        return [obj.object_name for obj in objects]
    except Exception:
        return []


# ─── Header ──────────────────────────────────────────────────────────────────
col_title, col_refresh = st.columns([5, 1])
with col_title:
    st.title("🏆 Oscars de la Presse Marocaine")
    st.caption(f"Pipeline Bronze → Silver → Gold | MinIO + PostgreSQL | {datetime.now().strftime('%d/%m/%Y à %H:%M')}")
with col_refresh:
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("🔄 Actualiser"):
        st.cache_data.clear()
        st.rerun()

st.divider()

# ─── Chargement ──────────────────────────────────────────────────────────────
with st.spinner("Chargement des données depuis MinIO..."):
    df_silver, df_gold, err = load_from_minio()
    bronze_files = load_bronze_list()

if err:
    st.error(f"❌ Erreur MinIO : {err}")
    st.info("Vérifiez que MinIO tourne (`docker compose up -d`) et que les données ont été scrappées.")
    st.stop()

# ─── KPIs ────────────────────────────────────────────────────────────────────
col1, col2, col3, col4, col5 = st.columns(5)

total_articles = len(df_silver) if not df_silver.empty else 0
nb_sources     = df_silver["source"].nunique() if not df_silver.empty and "source" in df_silver.columns else 0
nb_langues     = df_silver["langue"].nunique()  if not df_silver.empty and "langue" in df_silver.columns else 0
nb_semaines    = len(bronze_files)
nb_oscars      = len(df_gold) if not df_gold.empty else 0

col1.metric("📰 Articles scrappés", total_articles)
col2.metric("📡 Sources actives",   nb_sources)
col3.metric("🌍 Langues détectées", nb_langues)
col4.metric("📅 Semaines couvertes", nb_semaines)
col5.metric("🏆 Oscars calculés",   nb_oscars)

st.divider()

# ─── Oscars ──────────────────────────────────────────────────────────────────
st.subheader("🏆 Oscars de la semaine")

if df_gold.empty:
    st.info("Aucun Oscar calculé. Lance `py gold/compute_oscars.py` pour les générer.")
else:
    semaines_dispo = sorted(df_gold["semaine"].unique(), reverse=True) if "semaine" in df_gold.columns else ["N/A"]
    semaine_choisie = st.selectbox("Semaine", semaines_dispo)
    df_s = df_gold[df_gold["semaine"] == semaine_choisie] if "semaine" in df_gold.columns else df_gold

    icons = {
        "media_prolifique":    "📰",
        "titre_long":          "📝",
        "categorie_dominante": "🏷️",
    }
    labels = {
        "media_prolifique":    "Média le plus prolifique",
        "titre_long":          "Titre le plus long",
        "categorie_dominante": "Catégorie dominante",
    }

    cols = st.columns(max(len(df_s), 1))
    for i, (_, row) in enumerate(df_s.iterrows()):
        if i >= len(cols):
            break
        cat = row.get("categorie", row.get("type", "oscar"))
        val = row.get("valeur", row.get("value", "—"))
        score = row.get("score", row.get("count", ""))
        with cols[i]:
            st.markdown(f"""
            <div class='oscar-card'>
                <h3>{icons.get(cat, '🏆')} {labels.get(cat, cat)}</h3>
                <p style='font-size:1.2em; font-weight:bold'>{val}</p>
                <p style='opacity:0.7'>Score : {score}</p>
            </div>
            """, unsafe_allow_html=True)

st.divider()

# ─── Graphiques ──────────────────────────────────────────────────────────────
if not df_silver.empty:
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("📊 Articles par source")
        if "source" in df_silver.columns:
            df_src = df_silver["source"].value_counts().reset_index()
            df_src.columns = ["source", "nb"]
            fig = px.bar(
                df_src, x="source", y="nb", color="source",
                color_discrete_sequence=["#0f3460", "#533483", "#e94560", "#16213e", "#1a78c2"],
                text="nb",
            )
            fig.update_traces(textposition="outside")
            fig.update_layout(showlegend=False, margin=dict(t=20, b=20), plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True)

    with col_right:
        st.subheader("🌍 Répartition par langue")
        if "langue" in df_silver.columns:
            df_lang = df_silver["langue"].value_counts().reset_index()
            df_lang.columns = ["langue", "nb"]
            fig2 = px.pie(
                df_lang, names="langue", values="nb",
                color_discrete_sequence=["#0f3460", "#533483", "#e94560", "#1a78c2", "#00e676"],
                hole=0.4,
            )
            fig2.update_layout(margin=dict(t=20, b=20))
            st.plotly_chart(fig2, use_container_width=True)

    # Évolution temporelle
    st.subheader("📈 Évolution des articles par semaine")
    semaine_col = "semaine" if "semaine" in df_silver.columns else "_semaine"
    if semaine_col in df_silver.columns and "source" in df_silver.columns:
        df_evo = df_silver.groupby([semaine_col, "source"]).size().reset_index(name="nb")
        fig3 = px.line(
            df_evo, x=semaine_col, y="nb", color="source", markers=True,
            color_discrete_sequence=["#0f3460", "#533483", "#e94560", "#1a78c2"],
        )
        fig3.update_layout(margin=dict(t=20, b=20), plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig3, use_container_width=True)

    st.divider()

    # ─── Tableau articles ─────────────────────────────────────────────────────
    st.subheader("📋 Derniers articles scrappés")

    cols_affich = [c for c in ["titre", "source", "langue", "categorie", "date"] if c in df_silver.columns]
    df_show = df_silver[cols_affich].copy()
    if "date" in df_show.columns:
        df_show = df_show.sort_values("date", ascending=False)

    col_f1, col_f2 = st.columns(2)
    if "source" in df_show.columns:
        filtre_src = col_f1.selectbox("Source", ["Toutes"] + sorted(df_show["source"].dropna().unique().tolist()))
        if filtre_src != "Toutes":
            df_show = df_show[df_show["source"] == filtre_src]
    if "langue" in df_show.columns:
        filtre_lang = col_f2.selectbox("Langue", ["Toutes"] + sorted(df_show["langue"].dropna().unique().tolist()))
        if filtre_lang != "Toutes":
            df_show = df_show[df_show["langue"] == filtre_lang]

    st.dataframe(df_show.head(100), use_container_width=True, hide_index=True)

else:
    st.warning("Aucune donnée Silver trouvée dans MinIO. Lance le pipeline complet d'abord.")

# ─── Statut pipeline ─────────────────────────────────────────────────────────
st.divider()
st.subheader("⚙️ Statut du pipeline")

col_s1, col_s2, col_s3, col_s4 = st.columns(4)
col_s1.markdown(f"**Bronze** {'<span class=status-ok>✅</span>' if bronze_files else '<span class=status-warn>⚠️</span>'} {len(bronze_files)} fichier(s)", unsafe_allow_html=True)
col_s2.markdown(f"**Silver** {'<span class=status-ok>✅</span>' if not df_silver.empty else '<span class=status-warn>⚠️</span>'} {len(df_silver)} articles", unsafe_allow_html=True)
col_s3.markdown(f"**Gold** {'<span class=status-ok>✅</span>' if not df_gold.empty else '<span class=status-warn>⚠️</span>'} {len(df_gold)} oscar(s)", unsafe_allow_html=True)
col_s4.markdown(f"**MinIO** <span class=status-ok>✅ Connecté</span>", unsafe_allow_html=True)

st.caption("oscars-presse — Pipeline Bronze → Silver → Gold | MinIO + PostgreSQL | Streaming RSS + DAG Airflow")