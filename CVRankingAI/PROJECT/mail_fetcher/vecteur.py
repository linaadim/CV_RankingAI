from sentence_transformers import SentenceTransformer
from pymongo import MongoClient
from sklearn.cluster import KMeans
from sklearn.metrics.pairwise import cosine_similarity
import os
import os
os.environ["LOKY_MAX_CPU_COUNT"] = "4"  # Remplace par le nombre de cœurs que tu veux utiliser
# Connexion MongoDB
client = MongoClient("mongodb://localhost:27017/")
db = client["CV"]
cv_collection = db["cv_urls"]
job_collection = db["poste"]

# Charger les textes des candidats
documents_candidats = [
    cv.get("Texte_Extrait", "")
    for cv in cv_collection.find({"extracted_ai": True})
]

# Vérification
if len(documents_candidats) < 2:
    print(f"Pas assez de CV pour faire du clustering (trouvé : {len(documents_candidats)}).")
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
