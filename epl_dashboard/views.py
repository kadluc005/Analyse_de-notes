from django.http import HttpResponse
from django.shortcuts import render, redirect
import pandas as pd
from io import StringIO
from .forms import CSVUploadForm
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
import plotly.express as px
from plotly.offline import plot


@csrf_exempt
def index(request):
    """Page d'accueil avec formulaire d'upload"""
    form = CSVUploadForm()

    if request.method == "POST":
        form = CSVUploadForm(request.POST, request.FILES)

        if form.is_valid():
            csv_file = request.FILES["csv_file"]

            if not csv_file.name.endswith(".csv"):
                messages.error(request, "Le fichier doit être un CSV")
                return render(request, "epl_dashboard/base.html", {"form": form})

            # Stocker le fichier en session
            request.session["csv_file"] = csv_file.read().decode("utf-8")

            messages.success(request, "Fichier importé avec succès ! Consultez les analyses ci-dessous.")
            return redirect("analyze")

    return render(request, "epl_dashboard/upload.html", {"form": form})


def cleanDf(csv_content):
    """Nettoie et prépare le DataFrame"""
    if not csv_content:
        return None

    try:
        df = pd.read_csv(StringIO(csv_content))
    except Exception:
        return None

    # Convertir la colonne note en numérique
    df["note"] = pd.to_numeric(df["note"], errors="coerce")
    df = df.dropna(subset=["note"])

    if df.empty:
        return None

    return df


def analyze(request):
    """Page d'analyse statistique"""
    csv_content = request.session.get("csv_file")

    if not csv_content:
        messages.warning(request, "Aucun fichier CSV trouvé. Veuillez d'abord importer un fichier.")
        return redirect("index")

    df = cleanDf(csv_content)

    if df is None:
        messages.error(request, "Erreur lors du traitement du fichier CSV.")
        return redirect("index")

    # Calcul des stats globales
    stats_globales = {
        "moyenne": round(df["note"].mean(), 2),
        "mediane": round(df["note"].median(), 2),
        "ecart_type": round(df["note"].std(), 2),
        "min": round(df["note"].min(), 2),
        "max": round(df["note"].max(), 2),
        "best_student": df.groupby("nom")["note"].mean().idxmax(),
        "worst_student": df.groupby("nom")["note"].mean().idxmin(),
        "best_subject": df.groupby("matiere")["note"].mean().idxmax(),
        "worst_subject": df.groupby("matiere")["note"].mean().idxmin(),
    }

    # Stats par étudiant
    stats_par_etudiant = (
        df.groupby("nom")["note"]
        .agg(["mean", "count"])
        .reset_index()
        .rename(columns={"mean": "moyenne", "count": "nb_notes"})
        .round(2)
        .sort_values("moyenne", ascending=False)
    )

    # Stats par matière
    stats_par_matiere = (
        df.groupby("matiere")["note"]
        .agg(["mean", "std"])
        .reset_index()
        .rename(columns={"mean": "moyenne", "std": "ecart_type"})
        .round(2)
        .sort_values("moyenne", ascending=False)
    )

    # Stats par enseignant
    stats_par_prof = (
        df.groupby("enseignant")["note"]
        .agg(["mean", "std", "count"])
        .reset_index()
        .rename(columns={"mean": "moyenne", "std": "ecart_type", "count": "nb_notes"})
        .round(2)
        .sort_values("moyenne", ascending=False)
    )

    context = {
        "stats_globales": stats_globales,
        "stats_par_etudiant": stats_par_etudiant.to_html(
            index=False,
            classes="ios-table",
            border=0,
            justify="left"
        ),
        "stats_par_matiere": stats_par_matiere.to_html(
            index=False,
            classes="ios-table",
            border=0,
            justify="left"
        ),
        "stats_par_prof": stats_par_prof.to_html(
            index=False,
            classes="ios-table",
            border=0,
            justify="left"
        ),
    }

    return render(request, "epl_dashboard/rapport.html", context)


def graphes(request):
    """Page des graphiques interactifs"""
    csv_content = request.session.get("csv_file")

    if not csv_content:
        messages.warning(request, "Aucun fichier CSV trouvé. Veuillez d'abord importer un fichier.")
        return redirect("index")

    df = cleanDf(csv_content)

    if df is None:
        messages.error(request, "Erreur lors du traitement du fichier CSV.")
        return redirect("index")

    # Histogramme de distribution
    fig_hist = px.histogram(
        df,
        x="note",
        nbins=20,
        title="Distribution des notes",
        labels={"note": "Note", "count": "Fréquence"},
        color_discrete_sequence=["#007AFF"]
    )
    fig_hist.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Arial, sans-serif", size=12, color="#3C3C43"),
        title_font=dict(size=18, color="#000"),
        xaxis=dict(showgrid=True, gridcolor="#F2F2F7"),
        yaxis=dict(showgrid=True, gridcolor="#F2F2F7"),
    )
    histogram_html = plot(fig_hist, output_type="div", include_plotlyjs=False)

    # Boxplot par matière
    fig_box = px.box(
        df,
        x="matiere",
        y="note",
        title="Répartition des notes par matière",
        labels={"note": "Note", "matiere": "Matière"},
        color="matiere",
        color_discrete_sequence=px.colors.qualitative.Set2
    )
    fig_box.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Arial, sans-serif", size=12, color="#3C3C43"),
        title_font=dict(size=18, color="#000"),
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="#F2F2F7"),
        showlegend=False
    )
    boxplot_html = plot(fig_box, output_type="div", include_plotlyjs=False)

    # Moyenne par enseignant
    mean_prof = df.groupby("enseignant", as_index=False)["note"].mean()
    mean_prof = mean_prof.sort_values("note", ascending=False)

    fig_bar = px.bar(
        mean_prof,
        x="enseignant",
        y="note",
        title="Moyenne des notes par enseignant",
        labels={"note": "Moyenne", "enseignant": "Enseignant"},
        color="note",
        color_continuous_scale=["#FF3B30", "#FF9500", "#34C759"]
    )
    fig_bar.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Arial, sans-serif", size=12, color="#3C3C43"),
        title_font=dict(size=18, color="#000"),
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="#F2F2F7"),
        showlegend=False
    )
    barplot_html = plot(fig_bar, output_type="div", include_plotlyjs=False)

    context = {
        "histogram": histogram_html,
        "boxplot": boxplot_html,
        "barplot": barplot_html,
    }
    
    return render(request, "epl_dashboard/graphes.html", context)


def semestres(request):
    """Page d'analyse par semestre"""
    csv_content = request.session.get("csv_file")

    if not csv_content:
        messages.warning(request, "Aucun fichier CSV trouvé. Veuillez d'abord importer un fichier.")
        return redirect("index")

    df = cleanDf(csv_content)

    if df is None or 'semestre' not in df.columns:
        messages.error(request, "Erreur lors du traitement du fichier CSV.")
        return redirect("index")

    # Stats globales par semestre
    stats_par_semestre = (
        df.groupby("semestre")["note"]
        .agg(["mean", "median", "std", "min", "max", "count"])
        .reset_index()
        .rename(columns={
            "mean": "moyenne",
            "median": "mediane",
            "std": "ecart_type",
            "min": "minimum",
            "max": "maximum",
            "count": "nb_notes"
        })
        .round(2)
    )

    # Graphique comparaison moyennes par semestre
    fig_semestre = px.bar(
        stats_par_semestre,
        x="semestre",
        y="moyenne",
        title="Moyenne générale par semestre",
        labels={"semestre": "Semestre", "moyenne": "Moyenne"},
        color="moyenne",
        color_continuous_scale=["#FF3B30", "#FF9500", "#34C759"],
        text="moyenne"
    )
    fig_semestre.update_traces(texttemplate='%{text:.2f}', textposition='outside', hovertemplate='Semestre: %{x}<br>Moyenne: %{y:.2f}<extra></extra>')
    fig_semestre.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Arial, sans-serif", size=12, color="#3C3C43"),
        showlegend=False
    )
    semestre_bar_html = plot(fig_semestre, output_type="div", include_plotlyjs=False)

    # Distribution des notes par semestre
    fig_dist = px.box(
        df,
        x="semestre",
        y="note",
        title="Distribution des notes par semestre",
        labels={"semestre": "Semestre", "note": "Note"},
        color="semestre"
    )
    fig_dist.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Arial, sans-serif", size=12, color="#3C3C43"),
        showlegend=False
    )
    semestre_box_html = plot(fig_dist, output_type="div", include_plotlyjs=False)

    # Matières par semestre
    matieres_par_semestre = {}
    for sem in df['semestre'].unique():
        df_sem = df[df['semestre'] == sem]
        matieres_par_semestre[sem] = (
            df_sem.groupby("matiere")["note"]
            .agg(["mean", "count"])
            .reset_index()
            .rename(columns={"mean": "moyenne", "count": "nb_notes"})
            .round(2)
            .sort_values("moyenne", ascending=False)
            .to_html(index=False, classes="ios-table", border=0)
        )

    context = {
        "stats_par_semestre": stats_par_semestre.to_html(
            index=False, classes="ios-table", border=0
        ),
        "semestre_bar": semestre_bar_html,
        "semestre_box": semestre_box_html,
        "matieres_par_semestre": matieres_par_semestre,
        "semestres_list": sorted(df['semestre'].unique()),
    }

    return render(request, "epl_dashboard/semestres.html", context)


def matieres(request):
    """Page d'analyse par matière"""
    csv_content = request.session.get("csv_file")

    if not csv_content:
        messages.warning(request, "Aucun fichier CSV trouvé. Veuillez d'abord importer un fichier.")
        return redirect("index")

    df = cleanDf(csv_content)

    if df is None:
        messages.error(request, "Erreur lors du traitement du fichier CSV.")
        return redirect("index")

    # Stats détaillées par matière
    stats_matieres = (
        df.groupby("matiere")["note"]
        .agg(["mean", "median", "std", "min", "max", "count"])
        .reset_index()
        .rename(columns={
            "mean": "moyenne",
            "median": "mediane",
            "std": "ecart_type",
            "min": "minimum",
            "max": "maximum",
            "count": "nb_notes"
        })
        .round(2)
        .sort_values("moyenne", ascending=False)
    )

    # Graphique ranking des matières
    fig_ranking = px.bar(
        stats_matieres,
        y="matiere",
        x="moyenne",
        orientation='h',
        title="Classement des matières par moyenne",
        labels={"matiere": "Matière", "moyenne": "Moyenne"},
        color="moyenne",
        color_continuous_scale=["#FF3B30", "#FF9500", "#34C759"],
        text="moyenne"
    )
    fig_ranking.update_traces(texttemplate='%{text:.2f}', textposition='outside')
    fig_ranking.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Arial, sans-serif", size=12, color="#3C3C43"),
        height=max(400, len(stats_matieres) * 40),
        showlegend=False
    )
    matiere_ranking_html = plot(fig_ranking, output_type="div", include_plotlyjs=False)

    # Distribution par matière
    fig_violin = px.violin(
        df,
        y="matiere",
        x="note",
        title="Distribution détaillée des notes par matière",
        labels={"matiere": "Matière", "note": "Note"},
        color="matiere",
        box=True,
        orientation='h'
    )
    fig_violin.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Arial, sans-serif", size=12, color="#3C3C43"),
        height=max(400, len(df['matiere'].unique()) * 50),
        showlegend=False
    )
    matiere_violin_html = plot(fig_violin, output_type="div", include_plotlyjs=False)

    # Détails par matière avec étudiants
    details_matieres = {}
    for matiere in df['matiere'].unique():
        df_mat = df[df['matiere'] == matiere]
        details_matieres[matiere] = {
            'stats': df_mat['note'].describe().round(2).to_dict(),
            'top_students': (
                df_mat.groupby("nom")["note"]
                .mean()
                .sort_values(ascending=False)
                .head(5)
                .round(2)
                .to_dict()
            ),
            'enseignant': df_mat['enseignant'].iloc[0] if 'enseignant' in df_mat.columns else 'N/A'
        }

    context = {
        "stats_matieres": stats_matieres.to_html(
            index=False, classes="ios-table", border=0
        ),
        "matiere_ranking": matiere_ranking_html,
        "matiere_violin": matiere_violin_html,
        "details_matieres": details_matieres,
        "matieres_list": sorted(df['matiere'].unique()),
    }

    return render(request, "epl_dashboard/matieres.html", context)


def professeurs(request):
    """Page d'analyse par professeur"""
    csv_content = request.session.get("csv_file")

    if not csv_content:
        messages.warning(request, "Aucun fichier CSV trouvé. Veuillez d'abord importer un fichier.")
        return redirect("index")

    df = cleanDf(csv_content)

    if df is None or 'enseignant' not in df.columns:
        messages.error(request, "Erreur lors du traitement du fichier CSV.")
        return redirect("index")

    # Stats détaillées par professeur
    stats_profs = (
        df.groupby("enseignant")["note"]
        .agg(["mean", "median", "std", "min", "max", "count"])
        .reset_index()
        .rename(columns={
            "mean": "moyenne",
            "median": "mediane",
            "std": "ecart_type",
            "min": "minimum",
            "max": "maximum",
            "count": "nb_notes"
        })
        .round(2)
        .sort_values("moyenne", ascending=False)
    )

    # Graphique comparaison professeurs
    fig_profs = px.bar(
        stats_profs,
        x="enseignant",
        y="moyenne",
        title="Moyenne des notes par enseignant",
        labels={"enseignant": "Enseignant", "moyenne": "Moyenne"},
        color="moyenne",
        color_continuous_scale=["#FF3B30", "#FF9500", "#34C759"],
        text="moyenne"
    )
    fig_profs.update_traces(texttemplate='%{text:.2f}', textposition='outside')
    fig_profs.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Arial, sans-serif", size=12, color="#3C3C43"),
        showlegend=False
    )
    prof_bar_html = plot(fig_profs, output_type="div", include_plotlyjs=False)

    # Distribution par professeur
    fig_prof_box = px.box(
        df,
        x="enseignant",
        y="note",
        title="Distribution des notes par enseignant",
        labels={"enseignant": "Enseignant", "note": "Note"},
        color="enseignant"
    )
    fig_prof_box.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Arial, sans-serif", size=12, color="#3C3C43"),
        showlegend=False
    )
    prof_box_html = plot(fig_prof_box, output_type="div", include_plotlyjs=False)

    # Détails par professeur
    details_profs = {}
    for prof in df['enseignant'].unique():
        df_prof = df[df['enseignant'] == prof]
        details_profs[prof] = {
            'matieres': df_prof['matiere'].unique().tolist() if 'matiere' in df_prof.columns else [],
            'nb_etudiants': df_prof['nom'].nunique(),
            'stats_matieres': (
                df_prof.groupby("matiere")["note"]
                .agg(["mean", "count"])
                .reset_index()
                .rename(columns={"mean": "moyenne", "count": "nb_notes"})
                .round(2)
                .sort_values("moyenne", ascending=False)
                .to_html(index=False, classes="ios-table", border=0)
            ) if 'matiere' in df_prof.columns else None
        }

    context = {
        "stats_profs": stats_profs.to_html(
            index=False, classes="ios-table", border=0
        ),
        "prof_bar": prof_bar_html,
        "prof_box": prof_box_html,
        "details_profs": details_profs,
        "profs_list": sorted(df['enseignant'].unique()),
    }

    return render(request, "epl_dashboard/professeurs.html", context)