from django.urls import path, include
from . import views

urlpatterns = [
    path('cv/', views.fetch_and_display_cvs, name='cv'),
    path('jobMatching/', views.job_matching, name='jobMatching'),
    path('download_cv/<str:filename>/', views.download_cv, name='download_cv'),
    path('login/', views.login_view, name='login'),
    path('cv/cvs', views.cv_list_by_category, name='liste_cvs_par_categorie'),
    path('cvs/', views.cv_list, name='cv_list'),
    path("personnel/", views.ajouter_personnel, name="personnel"),
    path("match_by_poste/", views.cv_match_view, name="cv_match_by_poste"),
    path('logout/', views.logout_view, name='logout'),
    path('create_user/', views.create_user_view, name='create_user'),  
    path('update_commentaire/', views.update_commentaire, name='update_commentaire'),
    path("update_entretien/", views.update_entretien, name="update_entretien"),
    path('', views.home_redirect, name='home'),
    path("enregistrer_entretien/", views.enregistrer_entretien, name="enregistrer_entretien"),
    path("entretiens_view/", views.entretiens_view, name="entretiens_view"),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path("cvs_retenus/", views.cvs_retenus_view, name="cvs_retenus"),
    path("enregistrer_suivi/", views.enregistrer_suivi, name="enregistrer_suivi"),
    path("cvs_ttf_view/", views.cvs_ttf_view, name="cvs_ttf_view"),
    path("periode_essai_view/", views.periode_essai_view, name="periode_essai_view"),
    path('cv/<str:filename>/', views.cv_details, name='cv_details'),

    path('api/suivi_cvs/', views.get_all_suivi_cvs, name='api_suivi_cvs'),

]