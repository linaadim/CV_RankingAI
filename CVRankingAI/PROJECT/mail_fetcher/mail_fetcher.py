import os, base64,time ,fitz ,pdfplumber,re,pymongo,json,nltk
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
phone_regex = r"(?:\(?\+?212\)?[\s\-]?)?(?:\d[\s\-]?){9,}"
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
    
 