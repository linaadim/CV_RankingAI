from bson import ObjectId
import  pymongo, datetime

# Connexion MongoDB
client = pymongo.MongoClient("mongodb://localhost:27017/")
db = client["CV"]
cv_collection = db["cv_urls"]
societes_col = db["Societe"]
collection = db["poste"]
perso_collection = db["Personnel"]
entretien_col = db["entretien"]
def filtrer_cvs_en_attente(selected_titre, selected_societe, selected_personnel, selected_date):
    filtres = {}
    # Filtrer par date de création du poste (si fournie)
    if selected_date:
        try:
            selected_date_obj = datetime.datetime.strptime(selected_date, "%Y-%m-%d")
            date_debut = datetime.datetime.combine(selected_date_obj, datetime.time.min)
            date_fin = datetime.datetime.combine(selected_date_obj, datetime.time.max)
            filtres["date_creation"] = {"$gte": date_debut, "$lte": date_fin}
        except ValueError:
            pass  # ignore date si invalide
    # Récupérer les postes filtrés (par date si elle existe)
    postes = list(collection.find(filtres))
    top_cv = []
    titre_lower = selected_titre.lower() if selected_titre else None
    societe_lower = selected_societe.lower() if selected_societe else None
    personnel_lower = selected_personnel.lower() if selected_personnel else None
    for poste in postes:
        poste_titre = str(poste.get("titre", "")).strip().lower()
        poste_societe = str(poste.get("societe", "")).strip().lower()
        poste_personnel = str(poste.get("personnel", "")).strip().lower()
        # Appliquer les filtres texte
        if titre_lower and titre_lower != poste_titre:
            continue
        if societe_lower and societe_lower != poste_societe:
            continue
        if personnel_lower and personnel_lower != poste_personnel:
            continue
        # Parcourir les CVs de ce poste
        for cv_data in poste.get("cvs", []):
            if cv_data.get("etat") == "en attente":
                cv_id = cv_data.get("cv_id")
                similarite = cv_data.get("similarite", 0)
                commentaire = cv_data.get("commentaire", "")
                cv_doc = cv_collection.find_one({"_id": ObjectId(cv_id)})
                if cv_doc:
                    top_cv.append({
                        "filename": cv_doc.get("filename"),
                        "similarite_poste": round(similarite, 6),
                        "etat": "etat",
                        "cv_id": str(cv_doc.get("_id")),
                        "commentaire": commentaire,
                        "societe": poste.get("societe", ""),
                        "personnel": poste.get("personnel", ""),
                        "titre": poste.get("titre", "Sans titre"),
                    })
    return top_cv
