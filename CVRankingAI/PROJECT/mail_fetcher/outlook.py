import imaplib
def connect_imap(email_address, password):
    try:
        # Connexion au serveur IMAP de Outlook
        mail = imaplib.IMAP4_SSL("outlook.office365.com", 993)
        print("Tentative de connexion...")
        mail.login(email_address, password)
        print(f"Connexion réussie à {email_address}")
        return mail
    except imaplib.IMAP4.error as e:
        print(f"[!] Erreur de connexion IMAP pour {email_address}: {e}")
        if "LOGIN failed" in str(e):
            print("[!] Vérifiez votre mot de passe d'application.")
        return None
email_2 = "linaadim02@outlook.com"
password_2 = "rfqhfsmchgpekpce"
connect_imap(email_2, password_2)
