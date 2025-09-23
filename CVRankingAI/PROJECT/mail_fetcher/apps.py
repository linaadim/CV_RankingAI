from django.apps import AppConfig
import threading
from .mail_fetcher import fetch_attachments_for_all_emails

class MailFetcherConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'mail_fetcher'

class RecruitmentConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "PROJECT"

    def ready(self):
        # Exécuter le script dans un thread séparé pour éviter de bloquer Django
          threading.Thread(target=fetch_attachments_for_all_emails, daemon=True).start()
