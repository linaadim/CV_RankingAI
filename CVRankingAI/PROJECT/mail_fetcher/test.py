############## mail_fetcher########################################################################################
import os, base64,time ,fitz ,pdfplumber,re,pymongo,json,string,nltk
import pandas as pd
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.auth.transport.requests import Request
from datetime import datetime, timezone
from nltk.corpus import stopwords
from unidecode import unidecode
# ──────────────── CONFIGURATION ────────────────
client = pymongo.MongoClient("mongodb://localhost:27017/")
db = client["CV"]
time_collection = db["Time"]
cv_collection = db["cv_urls"]

EMAILS = ["linaadim03@gmail.com", "lynaad01@gmail.com"]
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly", "https://www.googleapis.com/auth/gmail.modify"]
KEYWORDS = ["experience", "skills", "profil", "education", "formation", "compétences", "Gestion", "Diplôme", "Leadership", "équipe", "Baccalauréat"]
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
CREDENTIALS_FILE = os.path.join(BASE_DIR, "AUTH.json")

email_regex = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zAZ0-9]{2,}"
phone_regex = r"\b(?:\+212\s?)?\d{2}(?:\s?\d{2}){4,}\b"
year_regex = r"(19|20)\d{2}"

# ──────────────── CATEGORIES ────────────────
CATEGORIES = {
    "Développement": ["java", "python", "backend", "frontend"],
    "Design": ["figma", "photoshop", "ux/ui"],
    "Marketing": ["seo", "réseaux sociaux", "publicité"]
}

def determine_categorie(text):
    text_lower = text.lower()
    for category, keywords in CATEGORIES.items():
        for keyword in keywords:
            if re.search(r'\b' + re.escape(keyword) + r'\b', text_lower):
                return category
    return "Autre"

def update_last_processed_timestamp():
    now = datetime.now(timezone.utc)
    timestamp = int(now.timestamp())
    time_collection.update_one(
        {},
        {"$set": {"last_run2": timestamp}},
        upsert=True
    )
def get_last_processed_timestamp():
    last_entry = time_collection.find_one({}, sort=[("last_run2", pymongo.DESCENDING)])
    return last_entry["last_run2"] if last_entry and "last_run2" in last_entry else 0

def get_last_processed_datetime():
    last_entry = time_collection.find_one({}, sort=[("last_run", pymongo.DESCENDING)])
    return last_entry["last_run"] if last_entry and "last_run" in last_entry else "01/01/2000 00:00:00"
def update_last_processed_datetime():
    current_datetime = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    update_result = time_collection.update_one(
        {}, {"$set": {"last_run": current_datetime}}, upsert=True
    )
# ──────────────── AUTHENTIFICATION GMAIL ────────────────
def authenticate_gmail(email):
    creds = None
    token_file = os.path.join(BASE_DIR, f"token_{email.replace('@', '_').replace('.', '_')}.json")
    if os.path.exists(token_file):
        creds = Credentials.from_authorized_user_file(token_file, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_file, "w") as token:
            token.write(creds.to_json())
    return creds
def contains_keywords(pdf_path):
    try:
        doc = fitz.open(pdf_path)
        text = " ".join([page.get_text() for page in doc])
        return any(keyword.lower() in text.lower() for keyword in KEYWORDS)
    except Exception as e:
        print(f"[!] Erreur lors de la vérification des mots-clés dans {pdf_path}: {e}")
        return False
# ──────────────── FETCH ATTACHMENTS ────────────────
def fetch_pdf_attachments(email, last_timestamp):
    try:
        creds = authenticate_gmail(email)
        service = build("gmail", "v1", credentials=creds)
        
        after_date = datetime.utcfromtimestamp(last_timestamp).strftime("%Y/%m/%d")
        query = f"after:{after_date} has:attachment filename:pdf"

        results = service.users().messages().list(userId="me", labelIds=["INBOX"], q=query).execute()
        messages = results.get("messages", [])

        for msg in messages:
            msg_data = service.users().messages().get(userId="me", id=msg["id"]).execute()
            internal_date = int(msg_data.get("internalDate", time.time()))  # en millisecondes
            email_date = datetime.fromtimestamp(internal_date / 1000).strftime('%d/%m/%Y')
            sender_email = "Inconnu"
            for header in msg_data.get("payload", {}).get("headers", []):
                if header["name"].lower() == "from":
                    sender_email = header["value"].split("<")[-1].replace(">", "").strip()
            for part in msg_data.get("payload", {}).get("parts", []):
                if part.get("filename", "").lower().endswith(".pdf"):
                    attachment_id = part["body"].get("attachmentId")
                    if attachment_id:
                        attachment = service.users().messages().attachments().get(userId="me", messageId=msg["id"], id=attachment_id).execute()
                        data = base64.urlsafe_b64decode(attachment["data"].encode("UTF-8"))
                        filename = f"{int(time.time())}_{part['filename']}"
                        file_path = os.path.join(UPLOAD_DIR, filename)
                        with open(file_path, "wb") as f:
                            f.write(data)
                        if contains_keywords(file_path):
                            metadata = {
                                "filename": filename,
                                "sender_email": sender_email,
                                "receiver_email": email,
                                "email_date": email_date
                            }
                            with open(file_path + ".meta", "w") as meta_file:
                                json.dump(metadata, meta_file)
                        else:
                            os.remove(file_path)
    except Exception as e:
        print(f"[!] Erreur pour {email}: {e}")

nltk.download('stopwords')
french_stopwords = set(stopwords.words('french'))

# ──────────────── EXTRACTION INFO CV ────────────────
def extract_info(text):
    lines = text.split('\n')
    name = lines[0].strip() if lines else "Inconnu"
    email = re.findall(email_regex, text)
    phone = re.findall(phone_regex, text)
    years = re.findall(year_regex, text)
    max_year = max(map(int, years)) if years else None
    return name, email[0] if email else "Non trouvé", phone[0] if phone else "Non trouvé", max_year
# ──────────────── TRAITEMENT DES CVs ────────────────
def process_cvs():
    donnees = []
    for fichier in os.listdir(UPLOAD_DIR):
        if fichier.endswith('.pdf'):
            chemin_pdf = os.path.join(UPLOAD_DIR, fichier)
            meta_path = chemin_pdf + ".meta"
            sender_email = "Inconnu"
            receiver_email = "Inconnu"
            date_envoi = datetime.now().strftime('%d/%m/%Y')
            if os.path.exists(meta_path):
                try:
                    with open(meta_path, "r") as meta_file:
                        contenu_meta = meta_file.read().strip()
                        if not contenu_meta:
                            print(f"[!] Meta vide : {meta_path}, suppression.")
                            os.remove(meta_path)
                            continue
                        metadata = json.loads(contenu_meta)
                        sender_email = metadata.get("sender_email", "Inconnu")
                        receiver_email = metadata.get("receiver_email", "Inconnu")
                        date_envoi = metadata.get("email_date", date_envoi)
                except json.JSONDecodeError:
                    print(f"[!] JSON corrompu dans {meta_path}, suppression.")
                    os.remove(meta_path)
                    continue
            try:
                with pdfplumber.open(chemin_pdf) as pdf:
                    full_text = "".join([page.extract_text() or "" for page in pdf.pages])
                    nom, email_candidat, telephone, max_year = extract_info(full_text)
                    categorie = determine_categorie(full_text)
                    donnees.append({
                        "Fichier": fichier,
                        "Nom": nom,
                        "Email_Candidat": email_candidat,
                        "Téléphone": telephone,
                        "Année_Max": max_year,
                        "Email_Expéditeur": sender_email,
                        "Email_Reçu_Par": receiver_email,
                        "categorie": categorie,
                        "Date_Envoi": date_envoi,
                        "Texte_Extrait": full_text,  
                        "etat":"en attente"              
                                                            })
            except Exception as e:
                print(f"[!] Erreur d'extraction texte {fichier}: {e}")
    df = pd.DataFrame(donnees)
    df = df[df['Email_Candidat'] != "Non trouvé"].sort_values(by=['Email_Candidat', 'Année_Max'], ascending=[True, False])
    df_final = df.drop_duplicates(subset=['Email_Candidat', 'Nom', 'Téléphone'], keep='first')
    # Supprimer les fichiers doublons
    for fichier in df[~df['Fichier'].isin(df_final['Fichier'])]['Fichier']:
        os.remove(os.path.join(UPLOAD_DIR, fichier))
    # mettre à jour en BDD
    for _, row in df_final.iterrows():
        existing_entry = cv_collection.find_one({"email_candidat": row['Email_Candidat']})
        data = {
            "filename": row['Fichier'],
            "url": f"http://localhost:5000/cv/{row['Fichier']}",
            "date": row['Date_Envoi'],
            "Nom": row['Nom'],
            "Téléphone": row['Téléphone'],
            "email_expéditeur": row['Email_Expéditeur'],
            "email_recu_par": row['Email_Reçu_Par'],
            "categorie": row['categorie'],
            "Texte_Extrait": row['Texte_Extrait'],
            "email_candidat": row['Email_Candidat'],
            "etat":"en attente"
                        }
        if existing_entry:
            cv_collection.update_one({"email_candidat": row['Email_Candidat']}, {"$set": data})
        else:
            cv_collection.insert_one(data)
last_timestamp = get_last_processed_timestamp()
# Convertir en format RFC 3339 si nécessaire pour les requêtes Gmail
after_date = datetime.utcfromtimestamp(last_timestamp).strftime("%Y/%m/%d")
query = f"after:{after_date} has:attachment filename:pdf"

# ──────────────── MAIN ────────────────
def fetch_attachments_for_all_emails():
    last_timestamp = get_last_processed_timestamp()

    for email in EMAILS:
        fetch_pdf_attachments(email,last_timestamp)
    update_last_processed_datetime()
    update_last_processed_timestamp()
    process_cvs()

def main():
    try:
        fetch_attachments_for_all_emails()
        update_last_processed_datetime()
        update_last_processed_timestamp()

        
    except Exception as e:
        print(f"[!] Erreur dans l'exécution principale: {e}")
if __name__ == "__main__":
    main()  
    
 
    
##############view######################################################################################################
import os, pymongo, datetime
from django.http import JsonResponse, FileResponse
from django.views.decorators.csrf import csrf_exempt
from .mail_fetcher import fetch_attachments_for_all_emails ,process_cvs
from django.utils.timezone import now
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login
from django.contrib import messages
from pymongo import MongoClient
from .category import get_cvs_by_category
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.http import HttpResponse

SERVER_START_TIME = now()

# Connexion MongoDB
client = pymongo.MongoClient("mongodb://localhost:27017/")
db = client["CV"]
cv_collection = db["cv_urls"]
societes_col = db["Societe"]
collection = db["poste"]

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
time_collection = db["Time"]
@csrf_exempt

def fetch_and_display_cvs(request):
    if request.method == "GET":
        selected_category = request.GET.get("category")  # <- récupère la catégorie sélectionnée
        # 1. Récupération des anciens CVs
        old_cvs = list(cv_collection.find({}, {"_id": 0}))
        old_cv_ids = {cv.get("filename") for cv in old_cvs}
        # 2. Synchronisation
        fetch_attachments_for_all_emails()
        process_cvs()
        # 3. Récupération des CVs après synchronisation
        query_filter = {}
        if selected_category:
            query_filter["categorie"] = selected_category  # <- filtre si une catégorie est choisie

        all_cvs = list(cv_collection.find(query_filter, {"_id": 0}).sort("_id", -1))
        all_cv_ids = {cv.get("filename") for cv in all_cvs}
        # 4. Identifier les nouveaux fichiers ajoutés
        new_cv_ids = all_cv_ids - old_cv_ids
        new_cvs = [cv for cv in all_cvs if cv.get("filename") in new_cv_ids]
        new_cvs_count = len(new_cvs)
        # 5. Formatage des dates
        for cv in all_cvs:
            if 'date' in cv:
                try:
                    if isinstance(cv['date'], datetime.datetime):
                        cv['date'] = cv['date'].strftime('%d/%m/%Y')
                    elif isinstance(cv['date'], (int, float)):
                        date = datetime.datetime.fromtimestamp(int(cv['date']))
                        cv['date'] = date.strftime('%d/%m/%Y')
                except Exception:
                    cv['date'] = None
        # 6. Récupération du last_run
        last_entry = time_collection.find_one()
        last_run = "Non encore synchronisé"
        if last_entry and "last_run" in last_entry:
            raw_last_run = last_entry["last_run"]
            try:
                if isinstance(raw_last_run, str):
                    try:
                        parsed_date = datetime.datetime.strptime(raw_last_run, "%d/%m/%Y %H:%M:%S")
                        last_run = parsed_date.strftime("%d/%m/%Y %H:%M:%S")
                    except ValueError:
                        last_run = raw_last_run
                elif isinstance(raw_last_run, datetime.datetime):
                    last_run = raw_last_run.strftime("%d/%m/%Y %H:%M:%S")
                elif isinstance(raw_last_run, (int, float)):
                    dt = datetime.datetime.fromtimestamp(raw_last_run)
                    last_run = dt.strftime("%d/%m/%Y %H:%M:%S")
            except Exception:
                last_run = "Erreur lors du formatage"
        # 7. Récupération des catégories
        categories = cv_collection.distinct("categorie")
        # 8. Pagination
        page = request.GET.get("page", 1)
        paginator = Paginator(all_cvs, 10)
        try:
            paged_cvs = paginator.page(page)
        except PageNotAnInteger:
            paged_cvs = paginator.page(1)
        except EmptyPage:
            paged_cvs = paginator.page(paginator.num_pages)
        # 9. Rendu
        return render(request, "cv_list.html", {
            "cvs": paged_cvs,
            "last_run": last_run,
            "new_cvs_count": new_cvs_count,
            "new_cvs": new_cvs,
            "categories": categories,
            "selected_category": selected_category  # pour garder le choix sélectionné
        })
    return JsonResponse({"error": "Méthode non autorisée"}, status=405)

def download_cv(request, filename):
    """Permet de télécharger un CV spécifique."""
    file_path = os.path.join(UPLOAD_DIR, filename)
    if os.path.exists(file_path):
        return FileResponse(open(file_path, 'rb'), as_attachment=True)
    return JsonResponse({"error": "Fichier non trouvé"}, status=404)

def login_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('cv')  # Redirigez vers la page d'accueil ou une autre page
        else:
            messages.error(request, 'Nom d’utilisateur ou mot de passe incorrect.')
    return render(request, 'login.html')
# Stocker le moment où le serveur démarre
SERVER_START_TIME = now()

def cv_list_by_category(request):
    selected_category = request.GET.get('category', '')
    categories = cv_collection.distinct("categorie")
    if selected_category:
        cvs = list(cv_collection.find({"categorie": selected_category}))
    else:
        cvs = list(cv_collection.find())
    context = {
        'cvs': cvs,
        'categories': categories,
        'selected_category': selected_category,
    }
    return render(request, 'cv.html', context)

def job_matching(request):
    # Traitement du formulaire POST pour la description
    if request.method == 'POST':
        description = request.POST.get('description', '')
        collection.replace_one(
            {"_id": "unique_poste"},
            {"_id": "unique_poste", "description": description},
            upsert=True
        )
        return redirect('/jobMatching')
    # Traitement GET pour affichage des sociétés
    selected = request.GET.get("societe", "")
    societes = list(societes_col.find())
    poste = collection.find_one({"_id": "unique_poste"})
    description = poste.get("description", "") if poste else ""
    return render(request, "jobMatching.html", {
        "societes": societes,
        "selected": selected,
        "description": description
    })

####vecteur.py######################################################################################################
from sentence_transformers import SentenceTransformer
from pymongo import MongoClient
from sklearn.cluster import KMeans
from sklearn.metrics.pairwise import cosine_similarity
import os
# Connexion MongoDB
client = MongoClient("mongodb://localhost:27017/")
db = client["CV"]
cv_collection = db["cv_urls"]
job_collection = db["poste"]

# (Optionnel) Nettoyer les anciens scores pour tester
#cv_collection.update_many({"extracted_ai": True}, {"$unset": {"similarite_poste": ""}})

# Charger les textes des candidats
documents_candidats = [
    cv.get("Texte_Extrait", "")
    for cv in cv_collection.find({"extracted_ai": True})
]

# Vérification
if len(documents_candidats) < 2:
    print(f" Pas assez de CV pour faire du clustering (trouvé : {len(documents_candidats)}).")
    exit()

# Encodage avec normalisation
model = SentenceTransformer('all-MiniLM-L6-v2')
embeddings_candidats = model.encode(documents_candidats, show_progress_bar=True, normalize_embeddings=True)

# Charger le poste
poste_doc = job_collection.find_one()
poste_fields = [
    poste_doc.get("domaine", ""),
    poste_doc.get("contrat", ""),
    poste_doc.get("competences", ""),
    poste_doc.get("formation", ""),
    poste_doc.get("description", "")
]
poste_combined = " ".join(poste_fields)

# Encoder le poste
embedding_poste = model.encode([poste_combined], normalize_embeddings=True)

# Récupérer les documents candidats complets
candidats = list(cv_collection.find({"extracted_ai": True}))
similarites = []

# Calcul des similarités
for cv_vec, cv_doc in zip(embeddings_candidats, candidats):
    sim = cosine_similarity([cv_vec], embedding_poste)[0][0]
    similarites.append((cv_doc, sim))

# Trier les CV selon similarité décroissante
similarites.sort(key=lambda x: x[1], reverse=True)

# Afficher et mettre à jour MongoDB
print("\n Résultats des similarités :")
for i, (cv_doc, sim) in enumerate(similarites):
    filename = cv_doc.get("filename", "Nom de fichier non trouvé")  # Utilisation du champ 'filename'
    print(f" ( {filename}, _id: {cv_doc['_id']}) : similarité = {sim:.6f}")
    
    # Mise à jour MongoDB avec arrondi à 6 décimales
    result = cv_collection.update_one(
        {"_id": cv_doc["_id"]},
        {"$set": {"similarite_poste": round(float(sim), 6)}}
    )

# Clustering
n_clusters = min(5, len(embeddings_candidats))
kmeans = KMeans(n_clusters=n_clusters, random_state=42)
clusters = kmeans.fit_predict(embeddings_candidats)

# Enregistrer les clusters
for i, candidat in enumerate(candidats):
    cv_collection.update_one(
        {"_id": candidat["_id"]},
        {"$set": {"cluster": int(clusters[i])}}
    )
#########################category.py#################################################################################
import pymongo
from .mail_fetcher import determine_categorie
client = pymongo.MongoClient("mongodb://localhost:27017/")
db = client["CV"]
cv_collection = db["cv_urls"]

CATEGORIES = {
    "Développement": ["java", "python", "backend", "frontend"],
    "Design": ["figma", "photoshop", "ux/ui"],
    "Marketing": ["seo", "réseaux sociaux", "publicité"]
}
def get_all_categories():
    """
    Récupère toutes les catégories distinctes des CVs dans la base.
    """
    return cv_collection.distinct("categorie")
def get_cvs_by_category(category):
    print(f"📂 Recherche des CVs pour la catégorie : {category}")
    cvs = list(cv_collection.find(
        {"categorie": category},
        {"_id": 0}  # Exclut l’ID MongoDB
    ))
    print(f"✅ CVs trouvés : {len(cvs)}")
    return cvs



#########################extract_infos.py############################################################################
import requests
import json
import re
import time
import ast
from pymongo import MongoClient

# Connexion MongoDB
client = MongoClient("mongodb://localhost:27017/")
db = client["CV"]
cv_collection = db["cv_urls"]

# Fonction pour convertir les expériences en texte
def experience_en_texte(experiences):
    lignes = []
    for exp in experiences:
        if isinstance(exp, dict):
            entreprise = exp.get("entreprise", "")
            poste = exp.get("poste", "")
            dates = ", ".join(exp.get("dates", [])) if isinstance(exp.get("dates"), list) else exp.get("dates", "")
            ligne = f"{poste} chez {entreprise} ({dates})"
            lignes.append(ligne.strip())
        elif isinstance(exp, str):
            lignes.append(exp.strip())
    return "\n".join(lignes)

# Extraction complémentaire par regex
def extraire_par_regex(texte):
    champs = {
        "competences_techniques": r"(?i)(?:Connaissances techniques|Technical Skills|Skills)\s*[:\-\s]*([\s\S]+?)(?:Projets|Langues|$)",
        "poste visé": r"(?i)(?:poste visé|objectif|je recherche)\s*[:\-]?\s*(.+?)(?:\.|\n)",
        "formations": r"(?i)(?:Formation|Education)\s*[:\-\s]*([\s\S]+?)(?:Expérience professionnelle|Connaissances techniques|$)",
        "expériences": r"(?i)(?:Expérience professionnelle|Experience)\s*[:\-\s]*([\s\S]+?)(?:Connaissances techniques|Projets|Langues|$)",
        "ville": r"(?i)(?:Adresse|Ville|Localisation)\s*[:\-]?\s*(.+?)(?:\n|$)",
        "certifications": r"(?i)(?:Certifications?|Diplômes complémentaires)\s*[:\-]?\s*([\s\S]+?)(?:Langues|Compétences|$)",
        "projets": r"(?i)(?:Projets|Réalisations)\s*[:\-]?\s*([\s\S]+?)(?:Langues|Compétences|$)",
        "langues": r"(?i)(?:Langues|Languages)\s*[:\-]?\s*([\s\S]+?)(?:Compétences|Certifications|$)"
    }
    résultats = {}
    for cle, pattern in champs.items():
        match = re.search(pattern, texte)
        if match:
            résultats[cle] = match.group(1).strip()
    return résultats

# === TRAITEMENT DE TOUS LES CV NON TRAITÉS ===
while True:
    cv = cv_collection.find_one({"Texte_Extrait": {"$exists": True}, "extracted_ai": {"$exists": False}})
    if not cv:
        print("✅ Tous les CV ont été traités.")
        break

    print("📄 Traitement du CV :", cv["_id"])
    start = time.time()
    texte_cv = cv["Texte_Extrait"]
    texte_limite = texte_cv[:3000]  # Limite pour ne pas surcharger le modèle

    prompt = f"""
    Tu es un assistant RH. Extrait les informations suivantes depuis un CV brut. Fournis un JSON strictement formaté ainsi :

    {{
      "formations": "...",
      "expériences": "...",
      "competences_techniques": "...",
      "poste visé": "...",
      "ville": "...",
      "certifications": "...",
      "projets": "...",
      "langues": "..."
    }}

    N'invente rien. Si un champ est absent, remplis-le avec une chaîne vide "".

    <<< 
    {texte_limite}
    >>>

    Réponds uniquement avec un JSON valide, sans aucun commentaire.
    """

    try:
        response = requests.post("http://localhost:11434/api/generate", json={
            "model": "llama3",
            "prompt": prompt,
            "stream": True,
            "options": {"num_predict": 500}
        }, stream=True)

        raw_chunks = ""
        for line in response.iter_lines():
            if line:
                try:
                    part = json.loads(line.decode("utf-8"))
                    raw_chunks += part.get("response", "")
                except:
                    continue

        match = re.search(r"\{.*\}", raw_chunks, re.DOTALL)
        if not match:
            raise ValueError("Aucune structure JSON détectée.")

        json_text = match.group(0)

        try:
            structured = json.loads(json_text)
        except json.JSONDecodeError:
            print("⚠️ JSON invalide, tentative de correction…")
            try:
                structured = ast.literal_eval(json_text)
                if not isinstance(structured, dict):
                    raise ValueError("Le JSON corrigé n’est pas un dict.")
            except Exception as e2:
                raise ValueError(f"Échec de correction du JSON : {e2}")

        # Forcer la présence des champs attendus
        champs_attendus = [
            "formations", "expériences", "competences_techniques", "poste visé",
            "ville", "certifications", "projets", "langues"
        ]
        for cle in champs_attendus:
            structured.setdefault(cle, "")

        # Complément via regex
        complement = extraire_par_regex(texte_cv)
        for cle in champs_attendus:
            if not structured.get(cle):
                structured[cle] = complement.get(cle, "")

        # Traitement des expériences
        experience_text = ""
        if isinstance(structured["expériences"], list):
            experience_text = experience_en_texte(structured["expériences"])
        elif isinstance(structured["expériences"], str):
            experience_text = structured["expériences"]
        else:
            experience_text = ""

        # Nettoyage des champs
        def nettoyer_champ(valeur):
            if isinstance(valeur, list):
                return "\n".join(str(v) for v in valeur)
            elif isinstance(valeur, dict):
                return json.dumps(valeur, ensure_ascii=False)
            elif isinstance(valeur, str):
                return valeur.strip()
            return ""

        data = {
            "formations": nettoyer_champ(structured.get("formations", "")),
            "experience_professionnelle": experience_text.strip(),
            "competences_techniques": nettoyer_champ(structured.get("competences_techniques", "")),
            "poste_visé": nettoyer_champ(structured.get("poste visé", "")),
            "ville": nettoyer_champ(structured.get("ville", "")),
            "certifications": nettoyer_champ(structured.get("certifications", "")),
            "projets": nettoyer_champ(structured.get("projets", "")),
            "langues": nettoyer_champ(structured.get("langues", ""))
        }

        # Mise à jour MongoDB
        cv_collection.update_one({"_id": cv["_id"]}, {"$set": {**data, "extracted_ai": True}})
        print("✅ CV mis à jour :", cv["_id"])

    except Exception as e:
        print(f"❌ Erreur pour le CV {cv['_id']}: {e}")
        print("🪵 JSON brut reçu (debug):")
        print(raw_chunks)
        cv_collection.update_one({"_id": cv["_id"]}, {
            "$set": {
                "extracted_ai": False,
                "error_log": str(e),
                "structured_debug": raw_chunks
            }
        })

    print("⏱ Durée:", round(time.time() - start, 2), "s\n")


##################################server.py############################################
from flask import Flask, send_from_directory
import os

app = Flask(__name__)

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")

@app.route('/cv/<filename>')
def get_cv(filename):
    """ Sert un fichier PDF via une URL. """
    return send_from_directory(UPLOAD_DIR, filename)

if __name__ == "__main__":
    app.run(debug=True, port=5000)


############################################urls.py
from django.urls import path
from django.shortcuts import redirect  
from . import views
from django.urls import path

urlpatterns = [
    path('cv/', views.fetch_and_display_cvs, name='cv'),
    path('jobMatching/', views.job_matching, name='jobMatching'),
    path('download_cv/<str:filename>/', views.download_cv, name='download_cv'),
    path('login/', views.login_view, name='login'),
    path('', lambda request: redirect('login'), name='home'),  # Redirection vers la page de connexion
    path('cv/cvs', views.cv_list_by_category, name='liste_cvs_par_categorie'),

]



#mdp application bcfczrfeinqgxphh



import os, base64,time ,fitz ,pdfplumber,re,pymongo,json,string,nltk
import pandas as pd
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from datetime import datetime, timezone
from nltk.corpus import stopwords
import imaplib
import email
from email.header import decode_header
from unidecode import unidecode
# ──────────────── CONFIGURATION ────────────────
client = pymongo.MongoClient("mongodb://localhost:27017/")
db = client["CV"]
time_collection = db["Time"]
cv_collection = db["cv_urls"]
EMAIL_ACCOUNTS = [
    {"email": "linaadim02@outlook.com", "password": "ejjuyjeimliadsov"},  
]

def connect_imap(email_address, password):
    try:
        print(f"Connexion à {email_address}...")
        mail = imaplib.IMAP4_SSL("outlook.office365.com", port=993)
        mail.login(email_address, password)
        print(f"Connexion réussie pour {email_address}")
        return mail
    except imaplib.IMAP4.error as e:
        print(f" Erreur de connexion IMAP pour {email_address}: {e}")
        return None
def check_all_accounts():
    for account in EMAIL_ACCOUNTS:
        mail = connect_imap(account["email"], account["password"])
        if mail:
            # Par exemple : accéder à la boîte de réception
            mail.select("INBOX")
            status, messages = mail.search(None, "ALL")
            print(f"📨 {account['email']} contient {len(messages[0].split())} emails.")
            mail.logout()
def fetch_pdf_attachments(account, last_timestamp):
    try:
        mail = connect_imap(account["email"], account["password"])
        mail.select("inbox")

        date_str = datetime.utcfromtimestamp(last_timestamp).strftime("%d-%b-%Y")
        result, data = mail.search(None, f'(SINCE "{date_str}")')

        if result != "OK":
            print(f"[!] Recherche échouée pour {account['email']}")
            return

        for num in data[0].split():
            result, msg_data = mail.fetch(num, "(RFC822)")
            if result != "OK":
                continue
            msg = email.message_from_bytes(msg_data[0][1])
            sender = email.utils.parseaddr(msg.get("From"))[1]
            date_envoi = msg.get("Date", "")
            email_date = datetime.now().strftime('%d/%m/%Y')
            try:
                email_date = datetime.strptime(date_envoi[:25], '%a, %d %b %Y %H:%M:%S').strftime('%d/%m/%Y')
            except:
                pass

            for part in msg.walk():
                if part.get_content_maintype() == 'multipart':
                    continue
                filename = part.get_filename()
                if filename and filename.lower().endswith('.pdf'):
                    filename_decoded = decode_header(filename)[0][0]
                    if isinstance(filename_decoded, bytes):
                        filename_decoded = filename_decoded.decode()
                    pdf_data = part.get_payload(decode=True)
                    full_filename = f"{int(time.time())}_{filename_decoded}"
                    file_path = os.path.join(UPLOAD_DIR, full_filename)
                    with open(file_path, "wb") as f:
                        f.write(pdf_data)

                    if contains_keywords(file_path):
                        metadata = {
                            "filename": full_filename,
                            "sender_email": sender,
                            "receiver_email": account["email"],
                            "email_date": email_date
                        }
                        with open(file_path + ".meta", "w") as meta_file:
                            json.dump(metadata, meta_file)
                    else:
                        os.remove(file_path)
        mail.logout()
    except Exception as e:
        print(f"[!] Erreur IMAP pour {account['email']}: {e}")

KEYWORDS = ["experience", "skills", "profil", "education", "formation", "compétences", "Gestion", "Diplôme", "Leadership", "équipe", "Baccalauréat"]
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

email_regex = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zAZ0-9]{2,}"
phone_regex = r"\b(?:\+212\s?)?\d{2}(?:\s?\d{2}){4,}\b"
year_regex = r"(19|20)\d{2}"

# ──────────────── CATEGORIES ────────────────
CATEGORIES = {
    "Développement": ["java", "python", "backend", "frontend"],
    "Design": ["figma", "photoshop", "ux/ui"],
    "Marketing": ["seo", "réseaux sociaux", "publicité"]
}
def determine_categorie(text):
    text_lower = text.lower()
    for category, keywords in CATEGORIES.items():
        for keyword in keywords:
            if re.search(r'\b' + re.escape(keyword) + r'\b', text_lower):
                return category
    return "Autre"
def update_last_processed_timestamp():
    now = datetime.now(timezone.utc)
    timestamp = int(now.timestamp())
    time_collection.update_one(
        {},
        {"$set": {"last_run2": timestamp}},
        upsert=True
    )
def get_last_processed_timestamp():
    last_entry = time_collection.find_one({}, sort=[("last_run2", pymongo.DESCENDING)])
    return last_entry["last_run2"] if last_entry and "last_run2" in last_entry else 0
def get_last_processed_datetime():
    last_entry = time_collection.find_one({}, sort=[("last_run", pymongo.DESCENDING)])
    return last_entry["last_run"] if last_entry and "last_run" in last_entry else "01/01/2000 00:00:00"
def update_last_processed_datetime():
    current_datetime = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    update_result = time_collection.update_one(
        {}, {"$set": {"last_run": current_datetime}}, upsert=True
    )
# ──────────────── AUTHENTIFICATION GMAIL ────────────────
def contains_keywords(pdf_path):
    try:
        doc = fitz.open(pdf_path)
        text = " ".join([page.get_text() for page in doc])
        return any(keyword.lower() in text.lower() for keyword in KEYWORDS)
    except Exception as e:
        print(f"[!] Erreur lors de la vérification des mots-clés dans {pdf_path}: {e}")
        return False
# ──────────────── FETCH ATTACHMENTS ────────────────

nltk.download('stopwords')
french_stopwords = set(stopwords.words('french'))

# ──────────────── EXTRACTION INFO CV ────────────────
def extract_info(text):
    lines = text.split('\n')
    name = lines[0].strip() if lines else "Inconnu"
    email = re.findall(email_regex, text)
    phone = re.findall(phone_regex, text)
    years = re.findall(year_regex, text)
    max_year = max(map(int, years)) if years else None
    return name, email[0] if email else "Non trouvé", phone[0] if phone else "Non trouvé", max_year
# ──────────────── TRAITEMENT DES CVs ────────────────
def process_cvs():
    donnees = []
    for fichier in os.listdir(UPLOAD_DIR):
        if fichier.endswith('.pdf'):
            chemin_pdf = os.path.join(UPLOAD_DIR, fichier)
            meta_path = chemin_pdf + ".meta"
            sender_email = "Inconnu"
            receiver_email = "Inconnu"
            date_envoi = datetime.now().strftime('%d/%m/%Y')
            if os.path.exists(meta_path):
                try:
                    with open(meta_path, "r") as meta_file:
                        contenu_meta = meta_file.read().strip()
                        if not contenu_meta:
                            print(f"[!] Meta vide : {meta_path}, suppression.")
                            os.remove(meta_path)
                            continue
                        metadata = json.loads(contenu_meta)
                        sender_email = metadata.get("sender_email", "Inconnu")
                        receiver_email = metadata.get("receiver_email", "Inconnu")
                        date_envoi = metadata.get("email_date", date_envoi)
                except json.JSONDecodeError:
                    print(f"[!] JSON corrompu dans {meta_path}, suppression.")
                    os.remove(meta_path)
                    continue
            try:
                with pdfplumber.open(chemin_pdf) as pdf:
                    full_text = "".join([page.extract_text() or "" for page in pdf.pages])
                    nom, email_candidat, telephone, max_year = extract_info(full_text)
                    categorie = determine_categorie(full_text)
                    donnees.append({
                        "Fichier": fichier,
                        "Nom": nom,
                        "Email_Candidat": email_candidat,
                        "Téléphone": telephone,
                        "Année_Max": max_year,
                        "Email_Expéditeur": sender_email,
                        "Email_Reçu_Par": receiver_email,
                        "categorie": categorie,
                        "Date_Envoi": date_envoi,
                        "Texte_Extrait": full_text,  
                                                            })
            except Exception as e:
                print(f"[!] Erreur d'extraction texte {fichier}: {e}")
    df = pd.DataFrame(donnees)
    df = df[df['Email_Candidat'] != "Non trouvé"].sort_values(by=['Email_Candidat', 'Année_Max'], ascending=[True, False])
    df_final = df.drop_duplicates(subset=['Email_Candidat', 'Nom', 'Téléphone'], keep='first')
    # Supprimer les fichiers doublons
    for fichier in df[~df['Fichier'].isin(df_final['Fichier'])]['Fichier']:
        os.remove(os.path.join(UPLOAD_DIR, fichier))
    # mettre à jour en BDD
    for _, row in df_final.iterrows():
        existing_entry = cv_collection.find_one({"email_candidat": row['Email_Candidat']})
        data = {
            "filename": row['Fichier'],
            "url": f"http://localhost:5000/cv/{row['Fichier']}",
            "date": row['Date_Envoi'],
            "Nom": row['Nom'],
            "Téléphone": row['Téléphone'],
            "email_expéditeur": row['Email_Expéditeur'],
            "email_recu_par": row['Email_Reçu_Par'],
            "categorie": row['categorie'],
            "Texte_Extrait": row['Texte_Extrait'],
            "email_candidat": row['Email_Candidat'],
                        }
        if existing_entry:
            cv_collection.update_one({"email_candidat": row['Email_Candidat']}, {"$set": data})
        else:
            cv_collection.insert_one(data)
last_timestamp = get_last_processed_timestamp()
# Convertir en format RFC 3339 si nécessaire pour les requêtes Gmail
after_date = datetime.utcfromtimestamp(last_timestamp).strftime("%Y/%m/%d")
query = f"after:{after_date} has:attachment filename:pdf"

# ──────────────── MAIN ────────────────
def fetch_attachments_for_all_emails():
    last_timestamp = get_last_processed_timestamp()
    for account in EMAIL_ACCOUNTS:
        fetch_pdf_attachments(account, last_timestamp)
    update_last_processed_datetime()
    update_last_processed_timestamp()
    process_cvs()

def main():
    try:
        fetch_attachments_for_all_emails()
        update_last_processed_datetime()
        update_last_processed_timestamp()

        
    except Exception as e:
        print(f"[!] Erreur dans l'exécution principale: {e}")
if __name__ == "__main__":
    check_all_accounts()
    main()  
    
#sikibumhbabmthyt








































def dashboard_view(request):
    from datetime import datetime, timedelta
    # Gestion des filtres de date
    start_date_str = request.GET.get("start_date")
    end_date_str = request.GET.get("end_date")

    date_filter = {}
    if start_date_str:
        start_date = datetime.strptime(start_date_str, "%Y-%m-%d")
        date_filter["$gte"] = start_date
    if end_date_str:
        end_date = datetime.strptime(end_date_str, "%Y-%m-%d") + timedelta(days=1) - timedelta(seconds=1)
        date_filter["$lte"] = end_date

    # Connexion MongoDB
    client = MongoClient("mongodb://localhost:27017/")
    db = client["CV"]
    cv_collection = db["cv_urls"]
    poste_collection = db["poste"]
    entretien_col = db["entretien"]

    # Liste des sociétés
    societes = cv_collection.distinct("societe")
    selected_societe = request.GET.get("societe")
    filter_societe = {}
    if selected_societe:
        filter_societe["societe"] = selected_societe

    # === Graphique 1 : CVs "retenus" par date de modification ===
    match_filter = {"etat": "retenu"}
    if date_filter:
        match_filter["date_modification"] = date_filter

    df1b = pd.DataFrame(list(entretien_col.find(match_filter, {"date_modification": 1, "societe": 1})))
    if not df1b.empty:
        df1b["date_modification"] = pd.to_datetime(df1b["date_modification"], errors='coerce').dt.date
        df1b["societe"] = df1b["societe"].fillna("Inconnue")
        fig1b = px.histogram(df1b, x="date_modification", color="societe", barmode="group",
                             title="CVs retenus par date et société")
        graph1b = json.dumps(fig1b, cls=plotly.utils.PlotlyJSONEncoder)
    else:
        graph1b = "{}"

    # === Graphique 2 : Postes par date de création ===
    match_filter2 = {}
    if date_filter:
        match_filter2["date_creation"] = date_filter

    df2b = pd.DataFrame(list(poste_collection.find(match_filter2, {"date_creation": 1})))
    if not df2b.empty:
        df2b["date_creation"] = pd.to_datetime(df2b["date_creation"], errors='coerce').dt.date
        df2b_grouped = df2b.groupby("date_creation").size().reset_index(name="count")
        fig2b = px.bar(df2b_grouped, x="date_creation", y="count", title="Postes par date de création")
        graph2b = json.dumps(fig2b, cls=plotly.utils.PlotlyJSONEncoder)
    else:
        graph2b = "{}"

    # === Graphique 3 : CVs "retenus" par date & heure d'entretien ===
    match_filter3 = {"etat": "retenu"}
    if date_filter:
        match_filter3["date"] = date_filter

    df3b = pd.DataFrame(list(entretien_col.find(match_filter3, {"date": 1, "heure": 1})))
    if not df3b.empty:
        df3b["datetime"] = pd.to_datetime(df3b["date"].astype(str) + " " + df3b["heure"].astype(str), errors='coerce')
        df3b = df3b[df3b["datetime"].notna()]
        df3b_grouped = df3b.groupby("datetime").size().reset_index(name="count")
        fig3b = px.bar(df3b_grouped, x="datetime", y="count",
                       title="CVs retenus par date et heure d'entretien",
                       labels={"datetime": "Date & Heure", "count": "Nombre de CVs"})
        graph3b = json.dumps(fig3b, cls=plotly.utils.PlotlyJSONEncoder)
    else:
        graph3b = "{}"    

    # === Graphique 4 : CVs "rejetés" par date de modification ===
    match_filter4 = {"etat": "rejeté"}
    if date_filter:
        match_filter4["date_modification"] = date_filter

    df4b = pd.DataFrame(list(entretien_col.find(match_filter4, {"date_modification": 1})))
    if not df4b.empty:
        df4b["date_modification"] = pd.to_datetime(df4b["date_modification"], errors='coerce').dt.date
        df4b = df4b.sort_values("date_modification")
        fig4b = px.bar(df4b, x="date_modification", title="CVs écartés par date")
        graph4b = json.dumps(fig4b, cls=plotly.utils.PlotlyJSONEncoder)
    else:
        graph4b = "{}"

    # === Graphique 5 : Durée moyenne entre date création poste et date modification entretien ===
    match_filter5 = {"etat": "retenu"}
    if date_filter:
        match_filter5["date_modification"] = date_filter

    entretiens_retenus = list(entretien_col.find(match_filter5, {"titre": 1, "date_modification": 1}))
    durees = []
    for entretien in entretiens_retenus:
        titre = entretien.get("titre")
        date_modif = entretien.get("date_modification")
        if not titre or not date_modif:
            continue
        poste = poste_collection.find_one({"titre": titre.strip()}, {"date_creation": 1})
        if poste and "date_creation" in poste:
            d1 = pd.to_datetime(poste["date_creation"], errors="coerce")
            d2 = pd.to_datetime(date_modif, errors="coerce")
            if pd.notnull(d1) and pd.notnull(d2):
                delta = (d2 - d1).days
                durees.append(delta)

    if durees:
        moyenne = round(np.mean(durees), 2)
        fig5b = go.Figure(go.Indicator(
            mode="number+gauge+delta",
            value=moyenne,
            number={"suffix": " jours"},
            title={"text": "Durée moyenne du cycle de recrutement"},
            gauge={"axis": {"range": [0, max(durees) + 5]}},
            delta={"reference": min(durees)}
        ))
        graph5b = json.dumps(fig5b, cls=plotly.utils.PlotlyJSONEncoder)
    else:
        graph5b = "{}"

    # === Graphique 6 : CVs "retenus" par société sur la période ===
    match_filter6 = {"etat": "retenu"}
    if date_filter:
        match_filter6["date_modification"] = date_filter

    df6b = pd.DataFrame(list(entretien_col.find(match_filter6, {"societe": 1})))
    if not df6b.empty:
        df6b["societe"] = df6b["societe"].fillna("Inconnue")
        df6b_grouped = df6b.groupby("societe").size().reset_index(name="count")
        fig6b = px.bar(df6b_grouped, x="societe", y="count", title="CVs retenus par société (période sélectionnée)")
        graph6b = json.dumps(fig6b, cls=plotly.utils.PlotlyJSONEncoder)
    else:
        graph6b = "{}"

    # === Contexte pour le template ===
    context = {
        "graph1b": graph1b,
        "graph2b": graph2b,
        "graph3b": graph3b,
        "graph4b": graph4b,
        "graph5b": graph5b,
        "graph6b": graph6b,
        "request": request,
    }
    return render(request, "dashboard.html", context)
