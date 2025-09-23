from dash import Dash, html, dcc, Output, Input
import plotly.express as px
import pandas as pd
from pymongo import MongoClient
import datetime
import plotly.graph_objects as go
from django_plotly_dash import DjangoDash
'''
# Connexion MongoDB
client = MongoClient("mongodb://localhost:27017")
db = client["CV"]
cv_collection = db["cv_urls"]
societes_col = db["Societe"]
collection_poste = db["poste"]
perso_collection = db["Personnel"]
entretien_col = db["entretien"]
print(Dash)

# Fonction d’initialisation des données
def get_data():
    df_cv = pd.DataFrame(list(cv_collection.find({}, {"_id": 0, "etat": 1, "date": 1})))
    print("CVs:", df_cv.shape)
    df_poste = pd.DataFrame(list(collection_poste.find({}, {"_id": 0, "titre": 1, "date_creation": 1})))
    print("Postes:", df_poste.shape)
    df_entretiens = pd.DataFrame(list(entretien_col.find({}, {"_id": 0, "cv_id": 1, "etat": 1, "societe": 1, "date_creation": 1, "titre": 1})))
    print("Entretiens:", df_entretiens.shape)
    return df_cv, df_poste, df_entretiens

# App Dash
app = DjangoDash("DashboardRH")

app.layout = html.Div([

    dcc.Graph(id='graph1'),  # dashboard1
    dcc.Graph(id='graph2'),  # dashboard2
    dcc.Graph(id='graph3'),  # dashboard3
    dcc.Graph(id='graph4'),  # dashboard4
    dcc.Graph(id='graph5'),  # dashboard5
    dcc.Graph(id='graph6'),  # dashboard6

    dcc.Interval(
        id='interval-component',
        interval=60*1000,  # 1 minute
        n_intervals=0
    )
])

@app.callback(
    Output('graph1', 'figure'),
    Output('graph2', 'figure'),
    Output('graph3', 'figure'),
    Output('graph4', 'figure'),
    Output('graph5', 'figure'),
    Output('graph6', 'figure'),
    Input('interval-component', 'n_intervals')
)
def update_dashboards(n):
    print("Callback triggered")

    df_cv, df_poste, df_entretiens = get_data()
    print("Data loaded")

    # --- Graph 1: CVs acceptés par société ---
    df_acceptes = df_entretiens[df_entretiens['etat'] == 'accepté']
    df_societe = df_acceptes['societe'].value_counts().reset_index()
    df_societe.columns = ['societe', 'count']
    fig1 = px.bar(df_societe, x='societe', y='count', title="CVs acceptés par société")

    # --- Graph 2: Nombre de postes ---
    fig2 = go.Figure(go.Indicator(
        mode="number",
        value=len(df_poste),
        title={"text": "Nombre de postes"}
    ))

    # --- Graph 3: Nombre de CVs par date (fichier CSV) ---
    df_cv['date'] = pd.to_datetime(df_cv['date'], errors='coerce', dayfirst=True)
    df_cv = df_cv.dropna(subset=['date'])
    df_csv_date = df_cv.groupby(df_cv['date'].dt.date).size().reset_index(name='nb_cv')
    fig3 = px.bar(df_csv_date, x='date', y='nb_cv', title="Nombre de CVs dans le fichier CSV par date")

    # --- Graph 4: CVs à retenir ---
    df_ret = df_entretiens[df_entretiens['etat'] == 'à retenir']
    fig4 = go.Figure(go.Indicator(
        mode="number",
        value=len(df_ret),
        title={"text": "CVs à retenir"}
    ))

    # --- Graph 5: CVs à écarter ---
    df_ecarte = df_entretiens[df_entretiens['etat'] == 'à écarter']
    fig5 = go.Figure(go.Indicator(
        mode="number",
        value=len(df_ecarte),
        title={"text": "CVs à écarter"}
    ))

    # --- Graph 6: Délai entre la création du poste et l'acceptation du CV ---
    df_acceptes = df_acceptes.dropna(subset=['date_creation', 'titre'])
    df_acceptes['date_creation'] = pd.to_datetime(df_acceptes['date_creation'], errors='coerce', dayfirst=True)

    df_poste = df_poste.dropna(subset=['titre', 'date_creation'])
    df_poste['date_creation'] = pd.to_datetime(df_poste['date_creation'], errors='coerce', dayfirst=True)

    df_poste_latest = df_poste.groupby('titre')['date_creation'].min().reset_index()
    merged = pd.merge(df_acceptes, df_poste_latest, on='titre', suffixes=('_entretien', '_poste'))
    merged = merged.dropna(subset=['date_creation_entretien', 'date_creation_poste'])
    merged['delta_jours'] = (merged['date_creation_entretien'] - merged['date_creation_poste']).dt.days

    fig6 = px.histogram(merged, x='delta_jours', nbins=20,
                        title="Délai (en jours) entre la création du poste et l'acceptation du CV")

    return fig1, fig2, fig3, fig4, fig5, fig6
'''
from django_plotly_dash import DjangoDash
from dash import html, dcc
import plotly.express as px

app = DjangoDash('DashboardRH')

app.layout = html.Div([
    html.H1("Test Dashboard RH"),
    dcc.Graph(figure=px.line(x=[1, 2, 3], y=[10, 20, 15]))
])
