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
        print(" Tous les CV ont été traités.")
        break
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
            print(" JSON invalide, tentative de correction…")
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
    except Exception as e:
        print(raw_chunks)
        cv_collection.update_one({"_id": cv["_id"]}, {
            "$set": {
                "extracted_ai": False,
                "error_log": str(e),
                "structured_debug": raw_chunks
            }
        })
    print("⏱ Durée:", round(time.time() - start, 2), "s\n")
