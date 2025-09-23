import pymongo

client = pymongo.MongoClient("mongodb://localhost:27017/")
db = client["CV"]
cv_collection = db["cv_urls"]
CATEGORIES = {
    "Développement": ["java", "python", "backend", "frontend"],
    "Design": ["figma", "photoshop", "ux/ui"],
    "Marketing": ["seo", "réseaux sociaux", "publicité"]
}
def get_all_categories():
    return cv_collection.distinct("categorie")

def get_cvs_by_category(category):
    cvs = list(cv_collection.find(
        {"categorie": category},
        {"_id": 0}  # Exclut l’ID MongoDB
    ))
    return cvs
