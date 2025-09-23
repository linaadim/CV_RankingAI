from django.db import models

class Personnel(models.Model):
    nom = models.CharField(max_length=100)
    societe = models.CharField(max_length=100)
    poste = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    telephone = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return f"{self.nom} ({self.societe})"
    
class Dummy(models.Model):  
    class Meta:
        permissions = [
        ("can_search_by_poste", "Chercher un CV"),
        ("can_see_selection", "Suivi des Candidatures"),
        ("Entretien", "Suivi des entretiens "),
        ("suivi_recrut", " programmer entretien "),
        ("PE", "PE "),
        ("TTF", "TTF "),
        ("can_create_user", " creer utilisateur "),

   ]
