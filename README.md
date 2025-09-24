 CVRankingAI – Système d’Automatisation et d’Optimisation du Recrutement

 📌 Contexte
Le processus de recrutement joue un rôle central dans le succès d'une entreprise en lui permettant de sélectionner les candidats les plus qualifiés pour combler les postes vacants.  
Cependant, l’abondance de CVs pose de nouveaux défis aux recruteurs, qui doivent trier, évaluer et classer les candidatures rapidement et avec précision.  

Ce projet de fin d’études se concentre sur la conception et le développement d’un **système intelligent et automatisé** capable de :
- Collecter des CV envoyés par e-mail,
- Extraire et analyser automatiquement les informations clés,
- Classer les candidats en fonction des offres d’emploi disponibles.

L’objectif est de réduire le temps et les efforts nécessaires pour trier les candidatures et aider les recruteurs à identifier plus efficacement les candidats les plus adaptés.



 ⚙️ Fonctionnalités principales

 1. 📥 Collecte automatique des CV
- Récupération des CV envoyés vers différentes adresses e-mail.
- Filtrage automatique des fichiers pour ne conserver que les CVs valides.

 2. 📝 Extraction de texte via Python
- Utilisation de **pdfplumber**  **PyMuPDF (fitz)** pour extraire de manière fiable et structurée le contenu textuel des fichiers PDF.
- Nettoyage et préparation des données pour l’analyse.

 3. 🔍 Analyse et Modélisation
- Extraction des entités clés (e-mail, numéro de téléphone, compétences, expériences professionnelles).
- Utilisation de **SpaCy** et **NLTK** pour le traitement du langage naturel (NLP).

 4. 🗄️ Stockage des données
- Utilisation de **MongoDB**, une base NoSQL flexible et scalable.
- Stockage des CVs et des informations extraites pour une récupération rapide et efficace.

 5. 🤖 Analyse et apprentissage automatique
- Application de techniques de **NLP** et de **clustering** pour regrouper les CVs par similarité.
- Algorithmes de **scoring** afin d’évaluer les candidatures selon des critères prédéfinis.
- Matching automatisé des CVs avec les offres d’emploi.

 6. 🌐 Visualisation et Interface Utilisateur
- Développement d’une application web avec **Django**.
- Interface permettant aux recruteurs de :
  - Consulter les profils candidats,
  - Visualiser les CVs classés par pertinence,
  - Gérer les données et les candidatures via une interface robuste et sécurisée.

 7. 👤 Gestion des utilisateurs et rôles
- L’administrateur a la possibilité de **créer des comptes utilisateurs** (recruteurs, managers, etc.).
- Pour chaque utilisateur, l’administrateur définit **les droits et privilèges d’accès** :
  - Consultation uniquement,
  - Validation de CVs,
  - Modification et gestion des données,
  - Administration complète.
- Ce système de **gestion des rôles** assure un contrôle précis et sécurisé de l’accès aux fonctionnalités.



 🛠️ Technologies utilisées

- **Python** : Scripts d’extraction et de traitement
- **pdfplumber, PyMuPDF (fitz)** : Extraction de texte depuis PDF
- **SpaCy, NLTK** : NLP et analyse des entités
- **MongoDB** : Base de données NoSQL pour le stockage
- **Scikit-learn** : Clustering et scoring des CVs
- **Django** : Interface utilisateur et gestion des droits
- **Git/GitHub** : Gestion du code source et collaboration
<img width="772" height="377" alt="image" src="https://github.com/user-attachments/assets/c02c4825-5881-4258-be1d-336771b059b2" />
<img width="778" height="354" alt="image" src="https://github.com/user-attachments/assets/c8914291-5b17-4f7c-baf8-a9900a7a306e" />



Un rapport détaillé du projet est disponible dans le dépôt :  
https://github.com/linaadim/CV_RankingAI/blob/12141cfc5e1eda06ef26051f1a3df75b8f3b87e3/ADIM_Lina-4-84.pdf
