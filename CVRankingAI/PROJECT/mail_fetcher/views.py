import os, pymongo, datetime, json,re,plotly
from django.http import JsonResponse, FileResponse
from django.views.decorators.csrf import csrf_exempt
from .mail_fetcher import fetch_attachments_for_all_emails ,process_cvs
from django.utils.timezone import now
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login
from django.contrib import messages
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from sentence_transformers import SentenceTransformer
from sklearn.cluster import KMeans
from sklearn.metrics.pairwise import cosine_similarity
from sentence_transformers import SentenceTransformer
from pymongo import DESCENDING
from bson import ObjectId
from .forms import PersonnelForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout
from django.contrib.auth.models import User, Permission
from django.contrib.auth.decorators import permission_required
from .filter import filtrer_cvs_en_attente
from collections import defaultdict
from django.conf import settings
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pymongo import MongoClient
import numpy as np
from collections import OrderedDict
import calendar
import locale
SERVER_START_TIME = now()
script_path = "PFE_01/PROJECT/mail_fetcher/vecteur.py"

# Connexion MongoDB
client = pymongo.MongoClient("mongodb://localhost:27017/")
db = client["CV"]
cv_collection = db["cv_urls"]
societes_col = db["societe"]
collection = db["poste"]
perso_collection = db["Personnel"]
entretien_col = db["entretien"]  
suivi_col = db["suivi_cvs"]
time_collection = db["Time"]

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads") 
os.makedirs(UPLOAD_DIR, exist_ok=True)


@csrf_exempt
@login_required
def fetch_and_display_cvs(request):
    if request.method == "GET":
        selected_category = request.GET.get("category")  #  récupère la catégorie sélectionnée
        # 1. Récupération des anciens CVs
        old_cvs = list(cv_collection.find({}, {"_id": 0}))
        old_cv_ids = {cv.get("filename") for cv in old_cvs}
        # 2. Synchronisation
        #fetch_attachments_for_all_emails()
        #process_cvs()
        # 3. Récupération des CVs après synchronisation
        query_filter = {}
        if selected_category:
            query_filter["categorie"] = selected_category  # filtre si une catégorie est choisie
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
    collection.delete_many({"titre": {"$exists": False}})
    return JsonResponse({"error": "Méthode non autorisée"}, status=405)

@login_required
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
            return redirect('cv')  
        else:
            messages.error(request, 'Nom d’utilisateur ou mot de passe incorrect.')
    return render(request, 'login.html')

# Stocker le moment où le serveur démarre
SERVER_START_TIME = now()



from django.shortcuts import render
from pymongo import MongoClient

def cv_details(request, filename):
    client = MongoClient("mongodb://localhost:27017/")
    db = client["CV"]
    cv_collection = db["cv_urls"]
    cv = cv_collection.find_one({"filename": filename})

    if not cv:
        return render(request, 'cv_not_found.html', {"filename": filename})

    return render(request, 'cv_details.html', {"cv": cv})




@login_required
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

@csrf_exempt
@login_required
@permission_required('mail_fetcher.can_search_by_poste', raise_exception=True)
def job_matching(request):
    # === ✅ Bloc autocomplete AJAX ===
    if request.method == "GET" and request.GET.get("autocomplete") == "personnel":
        query = request.GET.get("q", "").strip()
        regex_query = {"$regex": f"^{query}", "$options": "i"} if query else {}
        personnel_docs = list(perso_collection.find({"nom": regex_query}, {"nom": 1}))
        noms_personnels = [p["nom"] for p in personnel_docs if "nom" in p]
        return JsonResponse({"results": noms_personnels[:10]})

    if request.method == "POST" and request.content_type == "application/json":
        try:
            data = json.loads(request.body)
            cv_id_str = data.get("cv_id")
            new_etat = data.get("etat")
            poste_temp = request.session.get("poste_temp")
            cvs_temp = request.session.get("top_cv_temp", [])

            if not poste_temp or not cvs_temp:
                return JsonResponse({"status": "error", "message": "Aucun poste temporaire en session"}, status=400)

            if new_etat == "en attente":
                existing_poste = collection.find_one({
                    "titre": poste_temp["titre"],
                    "description": poste_temp["description"],
                    "societe": poste_temp["societe"],
                    "personnel": poste_temp["personnel"]
                })

                matching_cv = next((cv for cv in cvs_temp if cv["cv_id"] == cv_id_str), None)
                if not matching_cv:
                    return JsonResponse({"status": "error", "message": "CV non trouvé"}, status=400)

                # Récupérer le nom du candidat à partir de cv_urls
                cv_object_id = ObjectId(cv_id_str)
                cv_info = cv_collection.find_one({"_id": cv_object_id})
                nom_candidat = cv_info.get("Nom", "Inconnu") if cv_info else "Inconnu"

                cv_data = {
                    "cv_id": cv_id_str,
                    "etat": "en attente",
                    "similarite": float(matching_cv["similarite"]),
                    "nom": nom_candidat
                }


                if existing_poste:
                    collection.update_one(
                        {"_id": existing_poste["_id"]},
                        {"$addToSet": {"cvs": cv_data}}
                    )
                    poste_id = str(existing_poste["_id"])
                    message = "CV ajouté à un poste existant"
                else:
                    poste_doc = poste_temp.copy()
                    poste_doc["date_creation"] = datetime.datetime.now()
                    poste_doc["cvs"] = [cv_data]
                    nom_personnel = poste_doc.get("personnel")
                    if nom_personnel:
                        if not perso_collection.find_one({"nom": nom_personnel}):
                            perso_collection.insert_one({"nom": nom_personnel})
                    insert_result = collection.insert_one(poste_doc)
                    poste_id = str(insert_result.inserted_id)
                    message = "Nouveau poste créé avec CV"

                return JsonResponse({"status": "ok", "message": message, "poste_id": poste_id})
            return JsonResponse({"status": "ok", "message": "État mis à jour"})
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=400)

    # === ✅ Traitement formulaire classique (GET ou POST)
    societes_docs = list(societes_col.find({}, {"nom": 1}))
    societes = [s["nom"] for s in societes_docs if "nom" in s]
    personnel_docs = list(perso_collection.find({}, {"nom": 1}))
    noms_personnels = [p["nom"] for p in personnel_docs if "nom" in p]
    selected_societe = request.POST.get("societe", request.GET.get("societe", ""))
    selected_personnel = request.POST.get("personnel", request.GET.get("personnel", ""))
    selected_titre_poste = request.POST.get("titre_poste", request.GET.get("titre_poste", ""))
    description_poste = request.POST.get("description", "")

    # === ✅ Récupérer les CVs dont l'état ≠ "en attente"
    postes = list(collection.find({"cvs": {"$exists": True}}))
    cvs_non_en_attente = []
    for poste in postes:
        for cv in poste.get("cvs", []):
            etat_cv = cv.get("etat", "")
            if cv.get("etat") != "à retenir":
                cvs_non_en_attente.append({
                    "cv_id": cv.get("cv_id"),
                    "etat": etat_cv,
                    "similarite": cv.get("similarite"),
                    "poste_id": str(poste["_id"]),
                    "titre": poste.get("titre"),
                    "societe": poste.get("societe"),
                    "personnel": poste.get("personnel"),
                })

    if request.method == "POST":
        try:
            model = SentenceTransformer('all-MiniLM-L6-v2')
            candidats = list(cv_collection.find())
            documents_candidats = [cv.get("Texte_Extrait", "") for cv in candidats]

            if not description_poste or len(documents_candidats) < 2:
                return render(request, "jobmatching.html", {
                    "error": "Pas assez de données ou description manquante",
                    "top_cv": [],
                    "cvs_non_en_attente": cvs_non_en_attente,
                    "societes": societes,
                    "personnel": noms_personnels
                })

            embedding_poste = model.encode([description_poste], normalize_embeddings=True)
            embeddings_candidats = model.encode(documents_candidats, normalize_embeddings=True)
            similarites = [(cv_doc, cosine_similarity([cv_vec], embedding_poste)[0][0])
                           for cv_doc, cv_vec in zip(candidats, embeddings_candidats)]
            similarites.sort(key=lambda x: x[1], reverse=True)

            top_cv = []
            for i, (doc, sim) in enumerate(similarites[:100]):
                sim_float = float(sim)
                top_cv.append({
                    "filename": doc.get("filename"),
                    "similarite_poste": round(sim_float, 6),
                    "similarite": round(sim_float * 100, 1),
                    "cv_id": str(doc["_id"]),
                    "etat": "",
                    "is_first": i == 0
                })

            request.session["poste_temp"] = {
                "titre": selected_titre_poste,
                "description": description_poste,
                "societe": selected_societe,
                "personnel": selected_personnel
            }
            request.session["top_cv_temp"] = top_cv

            return render(request, "jobmatching.html", {
                "top_cv": top_cv,
                "cvs_non_en_attente": cvs_non_en_attente,
                "societes": societes,
                "selected_societe": selected_societe,
                "personnel": noms_personnels,
                "selected_personnel": selected_personnel,
                "selected_titre_poste": selected_titre_poste,
                "selected_description": description_poste
            })
        except Exception as e:
            return render(request, "jobmatching.html", {
                "error": str(e),
                "top_cv": [],
                "cvs_non_en_attente": cvs_non_en_attente,
                "societes": societes,
                "personnel": noms_personnels
            })

    return render(request, "jobmatching.html", {
        "top_cv": [],
        "cvs_non_en_attente": cvs_non_en_attente,
        "societes": societes,
        "personnel": noms_personnels
    })

@login_required
def cv_list(request):
    cvs = list(cv_collection.find({"extracted_ai": True}).sort("similarite_poste", -1))
    return render(request, "cv_list.html", {"cvs": cvs})

@login_required
@permission_required('mail_fetcher.can_see_selection', raise_exception=True)
def cv_match_view(request):
    if request.method == "GET" and request.GET.get("autocomplete") == "personnel":
        query = request.GET.get("q", "").strip()
        regex_query = {"$regex": f"^{query}", "$options": "i"} if query else {}
        personnel_docs = list(perso_collection.find({"nom": regex_query}, {"nom": 1}))
        noms_personnels = [p["nom"] for p in personnel_docs if "nom" in p]
        return JsonResponse({"results": noms_personnels[:10]})
    if request.GET.get("autocomplete") == "titre" and request.method == "GET":
        query = request.GET.get("q", "").strip()
        regex_query = {"$regex": f"^{query}", "$options": "i"} if query else {}
        titre_docs = list(collection .find({"titre": regex_query}, {"titre": 1}))
        titres = [p["titre"] for p in titre_docs if "titre" in p]
        return JsonResponse({"results": titres[:10]})
    selected_titre = request.GET.get("titre", "")
    selected_societe = request.GET.get("societe", "")
    selected_personnel = request.GET.get("personnel", "")
    selected_date = request.GET.get("date", "")
    cvs_filtrés = filtrer_cvs_en_attente(selected_titre, selected_societe, selected_personnel, selected_date)
    # Récupérer tous les entretiens et les organiser par cv_id
    entretiens_dict = {
        e["cv_id"]: e for e in entretien_col.find({}, {"cv_id": 1, "date": 1, "heure": 1})
    }
    cvs_sans_entretien = []
    for cv in cvs_filtrés:
        entretien = entretiens_dict.get(cv["cv_id"])
        if entretien:
            # Ce CV a déjà un entretien programmé, on l'exclut
            continue
        else:
            # Ce CV n'a pas encore d'entretien, on l'affiche
            cv["entretien"] = False
            cvs_sans_entretien.append(cv)
    # Grouper les CVs restants par titre
    cvs_groupes = defaultdict(list)
    for cv in cvs_sans_entretien:
        titre_poste = cv.get("titre", "Sans titre")
        cvs_groupes[titre_poste].append(cv)
    societes = [s["nom"] for s in societes_col.find({}, {"nom": 1})]
    personnel = [p["nom"] for p in perso_collection.find({}, {"nom": 1})]
    titres = [p["titre"] for p in collection.find({}, {"titre": 1}) if "titre" in p]
    return render(request, "non_attente.html", {
        "cvs_groupes": dict(cvs_groupes),
        "societes": societes,
        "personnel": personnel,
        "titres": titres,
        "selected_titre": selected_titre,
        "selected_societe": selected_societe,
        "selected_personnel": selected_personnel,
        "selected_date": selected_date,
    })

@login_required
@permission_required('mail_fetcher.can_add_staff', raise_exception=True)
def ajouter_personnel(request):
    societes = list(societes_col.find({}, {"nom": 1}))
    societes_choices = [(s["nom"], s["nom"]) for s in societes if "nom" in s]
    if request.method == "POST":
        form = PersonnelForm(request.POST, societes_choices=societes_choices)
        if form.is_valid():
            data = form.cleaned_data
            perso_collection.insert_one({
                "nom": data["nom"],
                "societe": data["societe"],
                "poste": data.get("poste", ""),
                "email": data.get("email", ""),
                "telephone": data.get("telephone", "")
            })
            return redirect("personnel")
    else:
        form = PersonnelForm(societes_choices=societes_choices)
    return render(request, "personnel.html", {"form": form})

def logout_view(request):
    logout(request)
    return redirect('login') 

@login_required
@permission_required('mail_fetcher.can_create_user', raise_exception=True)
def create_user_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        email = request.POST['email']
        user = User.objects.create_user(username=username, password=password, email=email)
        permissions = request.POST.getlist('permissions')
        for permission_id in permissions:
            permission = Permission.objects.get(id=permission_id)
            user.user_permissions.add(permission)
        user.save()
        return redirect('create_user')
    # Seulement les permissions personnalisées
    permissions = Permission.objects.filter(
        content_type__app_label='mail_fetcher',
        codename__in=[
            'can_search_by_poste',
            'can_see_selection',
            'Entretien',
            'suivi_recrut',
            'PE',
            'TTF',
            'can_create_user'
        ]
    )
    return render(request, 'create_user.html', {'permissions': permissions})

@csrf_exempt
def update_commentaire(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            cv_id = data.get('cv_id')
            titre = data.get('titre', '').strip()
            societe = data.get('societe', '').strip()
            personnel = data.get('personnel', '').strip()
            commentaire = data.get('commentaire', '')
            poste = collection.find_one({
                "titre": titre,
                "societe": societe,
                "personnel": personnel
            })
            if not poste:
                return JsonResponse({'error': 'Poste non trouvé'}, status=404)
            cvs = poste.get("cvs", [])
            updated = False
            for cv in cvs:
                if str(cv.get("cv_id")) == str(cv_id):
                    cv["commentaire"] = commentaire
                    updated = True
                    break
            if updated:
                collection.update_one(
                    {"_id": poste["_id"]},
                    {"$set": {"cvs": cvs}}
                )
                return JsonResponse({'success': True})
            else:
                return JsonResponse({'error': 'CV non trouvé dans ce poste'}, status=404)
        except Exception as e:
            print("Erreur serveur :", str(e))
            return JsonResponse({'error': 'Erreur serveur : ' + str(e)}, status=500)
    return JsonResponse({'error': 'Méthode non autorisée'}, status=405)
@csrf_exempt
def enregistrer_entretien(request):
    if request.method == "POST":
        data = json.loads(request.body)

        client = MongoClient("mongodb://localhost:27017/")
        db = client["CV"]
        cv_collection = db["cv_urls"]
        entretien_col = db["entretien"]

        cv_id = data.get("cv_id")

        # Récupérer le nom du candidat depuis la collection cv_urls
        try:
            cv_object_id = ObjectId(cv_id)
            cv_data = cv_collection.find_one({"_id": cv_object_id})
            nom_candidat = cv_data.get("Nom", "Inconnu") if cv_data else "Inconnu"
        except Exception:
            nom_candidat = "Inconnu"

        entretien = {
            "cv_id": cv_id,
            "nom": nom_candidat,
            "titre_poste": data.get("titre_poste"),
            "societe": data.get("societe"),
            "personnel": data.get("personnel"),
            "date_entretien": data.get("date_entretien"),
            "heure_entretien": data.get("heure_entretien"),
            "commentaire": data.get("commentaire"),
            "entretien_tech": data.get("entretien_tech"),
            "date_entretien_tech": data.get("date_entretien_tech"),
            "heure_entretien_tech": data.get("heure_entretien_tech"),
            "entretien_manager": data.get("entretien_manager"),
            "date_entretien_manager": data.get("date_entretien_manager"),
            "heure_entretien_manager": data.get("heure_entretien_manager"),
            "etat": "à retenir",
            "date_modification": datetime.datetime.now()
        }

        entretien_col.insert_one(entretien)
        return JsonResponse({"status": "success"})

@login_required
@permission_required('mail_fetcher.Entretien', raise_exception=True)
def entretiens_view(request):
    if request.method == "GET" and request.GET.get("autocomplete") == "personnel":
        query = request.GET.get("q", "").strip()
        regex_query = {"$regex": f"^{query}", "$options": "i"} if query else {}
        personnel_docs = list(perso_collection.find({"nom": regex_query}, {"nom": 1}))
        noms_personnels = [p["nom"] for p in personnel_docs if "nom" in p]
        return JsonResponse({"results": noms_personnels[:10]})
    if request.GET.get("autocomplete") == "titre" and request.method == "GET":
        query = request.GET.get("q", "").strip()
        regex_query = {"$regex": f"^{query}", "$options": "i"} if query else {}
        titre_docs = list(collection .find({"titre": regex_query}, {"titre": 1}))
        titres = [p["titre"] for p in titre_docs if "titre" in p]
        return JsonResponse({"results": titres[:10]})
    selected_titre = request.GET.get("titre", "")
    selected_societe = request.GET.get("societe", "")
    selected_personnel = request.GET.get("personnel", "")
    selected_date = request.GET.get("date", "")
    # Filtres dynamiques
    filtres = {}
    if selected_titre:
        filtres["titre"] = selected_titre
    if selected_societe:
        filtres["societe"] = selected_societe
    if selected_personnel:
        filtres["personnel"] = selected_personnel
    if selected_date:
        try:
            selected_date_obj = datetime.datetime.strptime(selected_date, "%Y-%m-%d").date()
            filtres["date"] = selected_date_obj.strftime("%Y-%m-%d")
        except ValueError:
            pass
    entretiens = list(entretien_col.find(filtres))
    entretiens_groupes = defaultdict(list)
    
    for e in entretiens:
        e["etat"] = e.get("etat", "").strip() or "à retenir"
        e["commentaire"] = e.get("commentaire", "")
        e["date_entretien"] = e.get("date_entretien", "")
        e["heure_entretien"] = e.get("heure_entretien", "")
        e["entretien_tech"] = e.get("entretien_tech", "")
        e["date_entretien_tech"] = e.get("date_entretien_tech", "")
        e["heure_entretien_tech"] = e.get("heure_entretien_tech", "")
        e["entretien_manager"] = e.get("entretien_manager", "")
        e["date_entretien_manager"] = e.get("date_entretien_manager", "")
        e["heure_entretien_manager"] = e.get("heure_entretien_manager", "")
        entretiens_groupes[e.get("titre_poste", "Sans titre")].append(e)

    societes = [s["nom"] for s in societes_col.find({}, {"nom": 1})]
    personnel = [p["nom"] for p in perso_collection.find({}, {"nom": 1})]
    titres = [p["titre"] for p in collection.find({}, {"titre": 1}) if "titre" in p]

    return render(request, "entretien.html", {
        "entretiens_groupes": dict(entretiens_groupes),
        "societes": societes,
        "personnel": personnel,
        "titres": titres,
        "selected_titre": selected_titre,
        "selected_societe": selected_societe,
        "selected_personnel": selected_personnel,
        "selected_date": selected_date,
    })

@csrf_exempt
def parse_date_safe(date_str):
    try:
        return datetime.datetime.strptime(date_str, "%Y-%m-%d")
    except (ValueError, TypeError):
        return None
@csrf_exempt
def update_entretien(request):
    if request.method == "POST":
        data = json.loads(request.body)

        update_fields = {
            "etat": data.get("etat"),
            "societe": data.get("societe"),
            "personnel": data.get("personnel"),
            "commentaire": data.get("commentaire", ""),
            "date_modification": datetime.datetime.now()
        }
        # Ajoute les dates converties
        info1_str = data.get("info1")
        info2_str = data.get("info2")

        info1_date = parse_date_safe(info1_str)
        info2_date = parse_date_safe(info2_str)

        if info1_str:
            update_fields["info1"] = info1_date if info1_date else info1_str
        if info2_str:
            update_fields["info2"] = info2_date if info2_date else info2_str
        print("Champs à mettre à jour :", update_fields)

        result = entretien_col.update_one(
    {"cv_id": data["cv_id"]},
    {"$set": update_fields}
)
        print("Documents modifiés :", result.modified_count)

        return JsonResponse({"status": "ok"})

    return JsonResponse({"error": "Méthode non autorisée"}, status=405)

def home_redirect(request):
    if request.user.is_authenticated:
        return redirect('dashboard')  # redirige vers la vue nommée 'cv'
    return redirect('login')  # sinon vers login
@csrf_exempt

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
    locale.setlocale(locale.LC_TIME, 'fr_FR.UTF-8')  # Pour affichage en français, nécessite Linux/Mac
    # Pour Windows, on peut manuellement traduire les mois ci-dessous.

    mois_fr = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin',
            'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']

    df1b = pd.DataFrame(list(entretien_col.find(match_filter, {"date_modification": 1, "societe": 1})))

    if not df1b.empty:
        df1b["date_modification"] = pd.to_datetime(df1b["date_modification"], errors='coerce', utc=True)
        df1b = df1b.dropna(subset=["date_modification"])

        # Extraire le mois (int) pour tri, et le nom du mois pour affichage
        df1b["mois_num"] = df1b["date_modification"].dt.month
        df1b["mois_nom"] = df1b["mois_num"].apply(lambda x: mois_fr[x - 1])  # mois en français
        df1b["societe"] = df1b["societe"].fillna("Inconnue")

        # Tri correct des mois
        df1b["mois_nom"] = pd.Categorical(df1b["mois_nom"], categories=mois_fr, ordered=True)

        # Créer le graphe
        fig1b = px.histogram(
            df1b,
            x="mois_nom",
            color="societe",
            barmode="group",
            histfunc="count",
            title=" Nombre de Candidat retenu "
        )

        fig1b = px.histogram(
    df1b,
    x="mois_nom",
    color="societe",
    barmode="group",
    histfunc="count",
    title="Nombre de Candidats retenus",
    color_discrete_map={
        "IM Alliance": "#30a3f5",
        "Cyclopharma": "#7D0581",
        "Binarios": "#ee28a2",
        "T2S": "#2c07f8",
        "T2S Holding": "#21f10e"
    }
)


        graph1b = json.dumps(fig1b, cls=plotly.utils.PlotlyJSONEncoder)
    else:
        graph1b = "{}"

    # === Graphique 2 : Postes par date de création ===

    # Supprimer tout filtre
    df2b = pd.DataFrame(list(poste_collection.find({}, {"date_creation": 1})))

    if not df2b.empty:
        df2b["date_creation"] = pd.to_datetime(df2b["date_creation"], errors='coerce')
        df2b = df2b.dropna(subset=["date_creation"])  # filtrer les dates invalides
        df2b["date_creation"] = df2b["date_creation"].dt.date

        df2b_grouped = df2b.groupby("date_creation").size().reset_index(name="count")
        
        print(df2b_grouped)  # debug

        fig2b = px.bar(
            df2b_grouped,
            x="date_creation",
            y="count",
            title="Postes à pourvoir"
        )

        fig2b.update_traces(marker_color="darkgreen")
        fig2b.update_layout(
            xaxis_title="Date de création du poste",
            yaxis_title="Nombre de postes"
        )

        graph2b = json.dumps(fig2b, cls=plotly.utils.PlotlyJSONEncoder)
    else:
        graph2b = "{}"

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

    entretiens_retenus = list(entretien_col.find(match_filter5, {"titre_poste": 1, "date_modification": 1}))
    durees = []

    for entretien in entretiens_retenus:
        titre = entretien.get("titre_poste")
        date_modif = entretien.get("date_modification")

        if not titre or not date_modif:
            continue

        poste = poste_collection.find_one({"titre": titre.strip()}, {"date_creation": 1})

        if poste and "date_creation" in poste:
            d1 = pd.to_datetime(poste["date_creation"], errors="coerce").tz_localize(None)
            d2 = pd.to_datetime(date_modif, errors="coerce").tz_localize(None)


            if pd.notnull(d1) and pd.notnull(d2):
                delta = (d2 - d1).days
                durees.append(delta)

    print("Durées calculées:", durees)  # Debug

    if durees:
        moyenne = round(np.mean(durees), 2)
        fig5b = go.Figure(go.Indicator(
            mode="number+gauge+delta",
            value=moyenne,
            number={"suffix": " jours", "font": {"color": "gray"}},
            title={"text": "Durée moyenne du cycle de recrutement", "font": {"color": "gray"}},
            gauge={
                "axis": {"range": [0, max(durees) + 5], "tickcolor": "gray"},
                "bar": {"color": "#888888"},
                "bgcolor": "white",
                "bordercolor": "#aaaaaa",
                "steps": [
                    {"range": [0, moyenne], "color": "#cccccc"},
                    {"range": [moyenne, max(durees) + 5], "color": "#eeeeee"}
                ]
            },
            delta={"reference": min(durees), "increasing": {"color": "gray"}}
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
    # === Graphique 7 : Durée moyenne de recrutement par mois de création (à partir de la collection 'entretien') ===
    match_filter7 = {"etat": "retenu"}
    if date_filter:
        match_filter7["date_modification"] = date_filter
    if selected_societe:
        match_filter7["societe"] = selected_societe

    # Récupération des entretiens retenus avec le titre du poste et la date_modification
    docs = list(entretien_col.find(match_filter7, {"titre_poste": 1, "date_modification": 1}))

    mois_fr = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin',
            'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre']

    data_mois = []

    for doc in docs:
        date_modif = doc.get("date_modification")
        titre_poste = doc.get("titre_poste")
        if not date_modif or not titre_poste:
            continue

        poste = poste_collection.find_one({"titre": titre_poste.strip()}, {"date_creation": 1})
        if not poste or "date_creation" not in poste:
            continue

        d1 = pd.to_datetime(poste["date_creation"], errors='coerce').tz_localize(None)
        d2 = pd.to_datetime(date_modif, errors='coerce').tz_localize(None)
        if pd.notnull(d1) and pd.notnull(d2) and (d2 - d1).days >= 0:
            mois = d1.month
            duree = (d2 - d1).days
            data_mois.append({"mois": mois, "duree": duree})

    # Génération du graphe si des données sont présentes
    if data_mois:
        df7b = pd.DataFrame(data_mois)
        moyennes_par_mois = df7b.groupby("mois")["duree"].mean().round(2).reset_index()
        moyennes_par_mois["mois_nom"] = moyennes_par_mois["mois"].apply(lambda x: mois_fr[x - 1])
        moyennes_par_mois["mois_nom"] = pd.Categorical(moyennes_par_mois["mois_nom"], categories=mois_fr, ordered=True)
        moyennes_par_mois = moyennes_par_mois.sort_values("mois_nom")

        fig7b = px.bar(
            moyennes_par_mois,
            x="mois_nom",
            y="duree",
            title="TTF par mois",
            labels={"mois_nom": "Mois", "duree": "Durée moyenne "}
        )
        fig7b.update_traces(marker_color="#FFD700")
        graph7b = json.dumps(fig7b, cls=plotly.utils.PlotlyJSONEncoder)
    else:
        graph7b = "{}"


     # === Graphique 8 : Durée moyenne de recrutement par trimestre (année 2025 uniquement) ===
    data_trimestre = []

    for doc in docs:
        date_modif = doc.get("date_modification")
        titre_poste = doc.get("titre_poste")

        if not date_modif or not titre_poste:
            continue

        poste = poste_collection.find_one({"titre": titre_poste.strip()}, {"date_creation": 1})

        if not poste or "date_creation" not in poste:
            continue

        d1 = pd.to_datetime(poste["date_creation"], errors='coerce')
        d2 = pd.to_datetime(date_modif, errors='coerce')

        if pd.notnull(d1) and pd.notnull(d2):
            d1 = d1.tz_localize(None) if d1.tzinfo else d1
            d2 = d2.tz_localize(None) if d2.tzinfo else d2

            if (d2 - d1).days >= 0:
                trimestre = f"T{((d1.month - 1) // 3) + 1}"
                data_trimestre.append({"trimestre": trimestre, "duree": (d2 - d1).days})
    trimestre_order = ["T1", "T2", "T3", "T4"]

    if data_trimestre:
        df8b = pd.DataFrame(data_trimestre)

# Convertir en str et filtrer pour sécurité
        df8b["trimestre"] = df8b["trimestre"].astype(str)
        df8b = df8b[df8b["trimestre"].isin(trimestre_order)]

        # Forcer catégorie ordonnée, même si certains trimestres manquent
        df8b["trimestre"] = pd.Categorical(df8b["trimestre"], categories=trimestre_order, ordered=True)

        # Calcul des moyennes
        moyennes_trimestre = df8b.groupby("trimestre")["duree"].mean().round(2).reset_index()

        # Assurer que tous les trimestres sont présents dans le DataFrame des moyennes
        moyennes_trimestre = moyennes_trimestre.set_index("trimestre").reindex(trimestre_order).fillna(0).reset_index()

        fig8b = px.bar(
            moyennes_trimestre,
            x="trimestre",
            y="duree",
            title="TTF par Trimestre",
            labels={"trimestre": "Trimestre", "duree": "Durée moyenne (jours)"}
        )

        fig8b.update_traces(marker_color="#8A2BE2")

        graph8b = json.dumps(fig8b, cls=plotly.utils.PlotlyJSONEncoder)

    else:
        graph8b = "{}"



    # === Graphique 9 : Durée moyenne de recrutement par année ===
    data_annee = []

    for doc in docs:
        date_modif = doc.get("date_modification")
        titre_poste = doc.get("titre_poste")
        if not date_modif or not titre_poste:
            continue

        poste = poste_collection.find_one({"titre": titre_poste.strip()}, {"date_creation": 1})
        if not poste or "date_creation" not in poste:
            continue

        d1 = pd.to_datetime(poste["date_creation"], errors='coerce').tz_localize(None)
        d2 = pd.to_datetime(date_modif, errors='coerce').tz_localize(None)

        if pd.notnull(d1) and pd.notnull(d2) and (d2 - d1).days >= 0:
            annee = d1.year
            data_annee.append({"annee": annee, "duree": (d2 - d1).days})

    if data_annee:
        df9b = pd.DataFrame(data_annee)
        moyennes_annee = df9b.groupby("annee")["duree"].mean().round(2).reset_index()
        moyennes_annee["annee"] = moyennes_annee["annee"].astype(str)

        fig9b = px.bar(
            moyennes_annee,
            x="annee",
            y="duree",
            title="TTF par année",
            labels={"annee": "Année", "duree": "Durée moyenne (jours)"}
        )
        fig9b.update_traces(marker_color="#DC143C")
        fig9b.update_layout(xaxis=dict(type='category', categoryorder='category ascending'))
        graph9b = json.dumps(fig9b, cls=plotly.utils.PlotlyJSONEncoder)
    else:
        graph9b = "{}"





    context = {
        "graph1b": graph1b,
        "graph2b": graph2b,
        "graph4b": graph4b,
        "graph5b": graph5b,
        "graph6b": graph6b,
        "graph7b": graph7b,
        "graph8b": graph8b,
        "graph9b": graph9b,

        "request": request,
    }
    return render(request, "dashboard.html", context)






@csrf_exempt
@login_required
@permission_required('mail_fetcher.suivi_recrut', raise_exception=True)
def cvs_retenus_view(request):
    # Connexion MongoDB
    client = MongoClient("mongodb://localhost:27017/")
    db = client["CV"]
    entretien_col = db["entretien"]
    suivi_col = db["suivi_cvs"]

    # Récupérer tous les CVs avec etat = 'retenu' dans 'entretien'
    cvs_retenus = list(entretien_col.find({"etat": "retenu"}))

    for cv in cvs_retenus:
        cv_id = cv.get("cv_id")
        nom = cv.get("nom", "Inconnu")  # pris directement de la collection entretien
        societe = cv.get("societe", "Inconnue")

        # Ajouter au dictionnaire pour le template (affichage)
        cv["nom"] = nom
        cv["societe"] = societe

        # Vérifie si déjà présent dans suivi_cvs
        existe = suivi_col.find_one({"cv_id": cv_id})
        if not existe:
            suivi_col.insert_one({
                "cv_id": cv_id,
                "etat": "retenu",
                "nom": nom,
                "societe": societe,
            })

    return render(request, "list.html", {"cvs": cvs_retenus})

import datetime
@csrf_exempt

def enregistrer_suivi(request):
    if request.method == "POST" and request.headers.get("x-requested-with") == "XMLHttpRequest":
        try:
            data = json.loads(request.body)

            client = MongoClient("mongodb://localhost:27017/")
            db = client["CV"]
            suivi_col = db["suivi_cvs"]
            
            suivi_data = {
                "cv_id": data.get("cv_id"),
                "nom": data.get("nom"),
                "societe": data.get("societe"),
                "type_recrutement": data.get("type_recrutement"),
                "nature_recrutement": data.get("nature_recrutement"),
                "categorie": data.get("categorie"),
                "type_contrat": data.get("type_contrat"),
                "fonction": data.get("fonction"),
                "division_dpt": data.get("division_dpt"),
                "candidat_valide": data.get("candidat_valide"),
                "avancement_recrutement": data.get("avancement_recrutement"),
                "date_demarrage": datetime.datetime.strptime(data.get("date_demarrage"), "%Y-%m-%d") if data.get("date_demarrage") else None,
                "salaire":data.get("salaire"),
                "commentaire": data.get("commentaire"),
            }

            # Mettez à jour ou insérez
            suivi_col.update_one(
                {"cv_id": data.get("cv_id")},
                {"$set": suivi_data},
                upsert=True
            )

            return JsonResponse({"status": "success"})
        
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)
    return JsonResponse({"status": "error", "message": "Requête invalide"}, status=400)





@csrf_exempt
def get_all_suivi_cvs(request):
    client = MongoClient("mongodb://localhost:27017/")
    db = client["CV"]
    suivi_col = db["suivi_cvs"]
    cvs = list(suivi_col.find({}, {"_id": 0}))  
    return JsonResponse({"cvs": cvs})

@csrf_exempt
@login_required
@permission_required('mail_fetcher.TTF', raise_exception=True)
def cvs_ttf_view(request):
    
    from django.shortcuts import render
    from django.http import JsonResponse
    from pymongo import MongoClient
    from bson import ObjectId
    from bson.errors import InvalidId
    from datetime import datetime
    client = MongoClient("mongodb://localhost:27017/")
    db = client["CV"]
    suivi_col = db["suivi_cvs"]
    entretien_col = db["entretien"]

    # --- POST : enregistrement AJAX ---
    if request.method == "POST":
        cv_id = request.POST.get("cv_id")
        info1_str = request.POST.get("info1")
        info2_str = request.POST.get("info2")

        try:
            object_id = ObjectId(cv_id)
        except InvalidId:
            return JsonResponse({"status": "error", "message": "ID invalide"}, status=400)

        try:
            info1 = datetime.strptime(info1_str, "%Y-%m-%d") if info1_str else None
            info2 = datetime.strptime(info2_str, "%Y-%m-%d") if info2_str else None
            ttf = (info2 - info1).days if info1 and info2 else ""
        except Exception:
            return JsonResponse({"status": "error", "message": "Format de date invalide"}, status=400)

        try:
            suivi_col.update_one(
                {"_id": object_id},
                {"$set": {
                    "info1": info1,
                    "info2": info2,
                    "TTF": ttf
                }}
            )
        except Exception as e:
            print("Erreur MongoDB :", e)  # 👈 utile pour debug
            return JsonResponse({"status": "error", "message": "Erreur serveur interne"}, status=500)

        return JsonResponse({"status": "success", "ttf": ttf})

    # --- GET : afficher la table ---
    cvs_affichage = []

    for suivi_cv in suivi_col.find():
        suivi_id = str(suivi_cv["_id"])
        cv_id = suivi_cv.get("cv_id")  # ce champ est une string (référence à cv dans 'entretien')
        entretien = entretien_col.find_one({"cv_id": cv_id}) if cv_id else None

        if entretien:
            info1 = entretien.get("info1")
            info2 = entretien.get("info2")
            ttf = (info2 - info1).days if info1 and info2 else ""

            cvs_affichage.append({
                "cv_id": suivi_id,
                "nom": entretien.get("nom", suivi_cv.get("nom", "")),
                "division": suivi_cv.get("division_dpt", ""),
                "info1": info1.strftime("%Y-%m-%d") if info1 else "",
                "info2": info2.strftime("%Y-%m-%d") if info2 else "",
                "ttf": ttf,
                "editable": False,
            })
        else:
            info1 = suivi_cv.get("info1")
            info2 = suivi_cv.get("info2")
            ttf = (info2 - info1).days if info1 and info2 else ""

            cvs_affichage.append({
                "cv_id": suivi_id,
                "nom": suivi_cv.get("nom", ""),
                "division": suivi_cv.get("division_dpt", ""),
                "info1": info1.strftime("%Y-%m-%d") if info1 else "",
                "info2": info2.strftime("%Y-%m-%d") if info2 else "",
                "ttf": ttf,
                "editable": True,
            })

    return render(request, "cvs_ttf.html", {"cvs": cvs_affichage})













@csrf_exempt
@login_required
@permission_required('mail_fetcher.PE', raise_exception=True)
def periode_essai_view(request):
    from django.shortcuts import render
    from django.http import JsonResponse
    from pymongo import MongoClient
    from bson import ObjectId
    from datetime import datetime, timedelta
    import json

    client = MongoClient("mongodb://localhost:27017/")
    db = client["CV"]
    suivi_col = db["suivi_cvs"]
    pe_col = db["PE"]

    if request.method == "POST":
        try:
            data = json.loads(request.body)
            print("Reçu :", data)

            cv_id = data.get("cv_id")
            date_str = data.get("date_demarage")
            duree_p1_str = data.get("duree_p1")
            statut_p1 = data.get("statut_p1")
            statut_p2 = data.get("statut_p2", "")  # valeur par défaut

            if not (cv_id and date_str and duree_p1_str and statut_p1):
                return JsonResponse({"status": "error", "message": "Données incomplètes"}, status=400)

            date_demarage = datetime.strptime(date_str, "%Y-%m-%d")
            duree_p1 = int(duree_p1_str)
            p1 = date_demarage + timedelta(days=duree_p1)

            pe_doc = {
                "cv_id": cv_id,
                "date_demarage": date_demarage,
                "duree_p1": duree_p1,
                "p1": p1,
                "statut_p1": statut_p1
            }

            if statut_p1 == "à renouveler":
                p2 = p1 + timedelta(days=duree_p1)
                pe_doc["p2"] = p2
                pe_doc["statut_p2"] = statut_p2 or "accepté"

            print("Document PE :", pe_doc)

          
            print("Enregistrement dans PE en cours...")
            result = pe_col.update_one({"cv_id": cv_id}, {"$set": pe_doc}, upsert=True)
            print("Résultat :", result.raw_result)

            # Test lecture
            saved = pe_col.find_one({"cv_id": cv_id})
            print("Document sauvegardé :", saved)


            return JsonResponse({"status": "success"})

        except Exception as e:
            print("Erreur serveur:", str(e))
            return JsonResponse({"status": "error", "message": str(e)}, status=500)

    cvs = list(suivi_col.find())

    for cv in cvs:
        cv_id = str(cv["_id"])
        cv["cv_id"] = cv_id

        # Chercher les infos PE associées à ce cv_id
        pe = pe_col.find_one({"cv_id": cv_id})
        if pe:
            # Fusionner les données PE dans le dict cv
            cv.update({
                "date_demarage": pe.get("date_demarage"),
                "duree_p1": pe.get("duree_p1"),
                "p1": pe.get("p1"),
                "statut_p1": pe.get("statut_p1"),
                "p2": pe.get("p2"),
                "statut_p2": pe.get("statut_p2"),
            })

    return render(request, "periode_essai.html", {"cvs": cvs})

