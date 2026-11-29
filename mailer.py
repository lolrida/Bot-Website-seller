"""Email automatiche dalla tua Gmail, SOLO a chi ha compilato il modulo dell'anteprima
(quindi ha chiesto di essere ricontattato e ha dato il consenso privacy).

Impostazioni (variabili d'ambiente, su Render in "Environment"):
  SF_GMAIL_UTENTE         il tuo indirizzo Gmail
  SF_GMAIL_APP_PASSWORD   la "password per le app" di Google (16 lettere), NON la password normale
Senza queste due variabili non parte nessuna email.
"""
import os
import re
import smtplib
import ssl
import threading
import traceback
from email.message import EmailMessage
from email.utils import formataddr

SMTP_HOST, SMTP_PORT = "smtp.gmail.com", 465
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def configurato() -> bool:
    return bool(os.environ.get("SF_GMAIL_UTENTE") and os.environ.get("SF_GMAIL_APP_PASSWORD"))


def _pulito(testo: str) -> str:
    """Niente a capo negli oggetti (evita intestazioni falsificate)."""
    return re.sub(r"[\r\n]+", " ", str(testo)).strip()


def invia(destinatario: str, oggetto: str, testo: str, mittente_nome: str) -> None:
    utente = os.environ["SF_GMAIL_UTENTE"]
    msg = EmailMessage()
    msg["From"] = formataddr((_pulito(mittente_nome) or utente, utente))
    msg["To"] = destinatario
    msg["Reply-To"] = utente
    msg["Subject"] = _pulito(oggetto)
    msg.set_content(testo)
    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, context=ssl.create_default_context(), timeout=30) as s:
        s.login(utente, os.environ["SF_GMAIL_APP_PASSWORD"])
        s.send_message(msg)


def testo_al_titolare(lead: dict, risposta: dict, cfg: dict) -> tuple[str, str]:
    studio, offerta = cfg["studio"], cfg["offerta"]
    nome = risposta.get("nome") or "titolare"
    oggetto = f"Il sito di {lead['nome']}: grazie per la richiesta"
    testo = f"""Gentile {nome},

grazie per aver chiesto informazioni sul sito di {lead['nome']}.

Ecco come procediamo:
1. Ti contattiamo entro un giorno lavorativo per conoscere meglio la tua attività.
2. Ci mandi qualche foto, i tuoi testi e, se vuoi, i prezzi o il menu.
3. In {offerta['giorni_consegna']} giorni il sito è online, con il tuo dominio.

Costo: {offerta['prezzo_realizzazione']} € una tantum + {offerta['prezzo_mensile']} € al mese (IVA esclusa), con dominio, hosting e piccole modifiche inclusi. Nessun obbligo finché non decidi di partire.

L'anteprima che abbiamo preparato è sempre qui:
{lead.get('url_anteprima', '')}

Per qualsiasi domanda puoi rispondere direttamente a questa email.

Cordiali saluti,
{studio['nome']}

---
Ricevi questa email perché hai compilato il modulo nell'anteprima del sito di {lead['nome']} chiedendo di essere ricontattato.
Se non desideri altre comunicazioni, rispondi scrivendo "NO" e non ti scriveremo più.
Informativa privacy: {studio.get('url_informativa_privacy', '')}
"""
    return oggetto, testo


def testo_notifica(lead: dict, risposta: dict) -> tuple[str, str]:
    oggetto = f"Nuovo interessato: {lead['nome']}"
    testo = f"""Un titolare ha compilato il modulo dell'anteprima.

Attività: {lead['nome']} ({lead.get('categoria', '')})
Indirizzo: {lead.get('via', '')} {lead.get('civico', '')}, {lead.get('cap', '')} {lead.get('citta', '')}
Nome: {risposta.get('nome', '')}
Email: {risposta.get('email', '') or '-'}
Telefono: {risposta.get('telefono', '') or '-'}
Anteprima: {lead.get('url_anteprima', '')}

Ricontattalo entro un giorno lavorativo.
"""
    return oggetto, testo


def gestisci_risposta(lead: dict, risposta: dict, cfg: dict, al_termine) -> None:
    """In un thread separato: email di conferma al titolare + avviso a te.
    al_termine(stato) viene chiamata con 'inviata', 'non configurata', 'nessuna email' o 'errore'."""
    def lavoro():
        if not configurato():
            al_termine("non configurata")
            return
        stato = "nessuna email"
        try:
            email = (risposta.get("email") or "").strip()
            if EMAIL_RE.match(email):
                oggetto, testo = testo_al_titolare(lead, risposta, cfg)
                invia(email, oggetto, testo, cfg["studio"]["nome"])
                stato = "inviata"
            oggetto, testo = testo_notifica(lead, risposta)
            invia(os.environ["SF_GMAIL_UTENTE"], oggetto, testo, "Shop Finder")
        except Exception:
            traceback.print_exc()
            stato = "errore"
        al_termine(stato)
    threading.Thread(target=lavoro, daemon=True).start()


# --- Richieste dalla pagina pubblica /cerca (chi le compila chiede di essere ricontattato) ---

def testo_conferma_richiesta(richiesta: dict, cfg: dict) -> tuple[str, str]:
    studio, offerta = cfg["studio"], cfg["offerta"]
    nome = richiesta.get("nome") or "titolare"
    attivita = richiesta.get("attivita") or "la tua attività"
    oggetto = f"Il sito di {attivita}: abbiamo ricevuto la tua richiesta"
    testo = f"""Gentile {nome},

grazie per averci scritto. Abbiamo ricevuto la tua richiesta per il sito di {attivita}.

Ecco come procediamo:
1. Ti contattiamo entro un giorno lavorativo.
2. Prepariamo un'anteprima gratuita del sito, da guardare con calma e senza impegno.
3. Se ti piace, in {offerta['giorni_consegna']} giorni il sito è online.

Costo: {offerta['prezzo_realizzazione']} € una tantum + {offerta['prezzo_mensile']} € al mese (IVA esclusa), con dominio, hosting e piccole modifiche inclusi. Nessun obbligo finché non decidi di partire.

Per qualsiasi domanda puoi rispondere direttamente a questa email.

Cordiali saluti,
{studio['nome']}

---
Ricevi questa email perché hai compilato il modulo sulla nostra pagina chiedendo di essere ricontattato.
Se non desideri altre comunicazioni, rispondi scrivendo "NO" e non ti scriveremo più.
Informativa privacy: {studio.get('url_informativa_privacy', '')}
"""
    return oggetto, testo


def testo_notifica_richiesta(richiesta: dict) -> tuple[str, str]:
    oggetto = f"Nuova richiesta dalla pagina: {richiesta.get('attivita') or 'attività'}"
    testo = f"""Qualcuno ha compilato il modulo della pagina pubblica (Cerca la tua attività).

Attività: {richiesta.get('attivita', '')}
Nome: {richiesta.get('nome', '')}
Email: {richiesta.get('email', '') or '-'}
Telefono: {richiesta.get('telefono', '') or '-'}
Messaggio: {richiesta.get('messaggio', '') or '-'}

Ricontattalo entro un giorno lavorativo.
"""
    return oggetto, testo


def gestisci_richiesta(richiesta: dict, cfg: dict, al_termine) -> None:
    """Come gestisci_risposta, per le richieste arrivate dalla pagina /cerca."""
    def lavoro():
        if not configurato():
            al_termine("non configurata")
            return
        stato = "nessuna email"
        try:
            email = (richiesta.get("email") or "").strip()
            if EMAIL_RE.match(email):
                oggetto, testo = testo_conferma_richiesta(richiesta, cfg)
                invia(email, oggetto, testo, cfg["studio"]["nome"])
                stato = "inviata"
            oggetto, testo = testo_notifica_richiesta(richiesta)
            invia(os.environ["SF_GMAIL_UTENTE"], oggetto, testo, "Shop Finder")
        except Exception:
            traceback.print_exc()
            stato = "errore"
        al_termine(stato)
    threading.Thread(target=lavoro, daemon=True).start()
