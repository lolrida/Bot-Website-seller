"""Funzioni condivise: percorsi, configurazione, archivio delle attività (leads)."""
import json
import os
import re
import threading
import unicodedata
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Online i dati vanno su un disco persistente: SF_DATA_DIR indica dove (es. /var/data)
_BASE = Path(os.environ["SF_DATA_DIR"]) if os.environ.get("SF_DATA_DIR") else ROOT
DATA_DIR = _BASE / "data"
OUTPUT_DIR = _BASE / "output"
PREVIEWS_DIR = OUTPUT_DIR / "anteprime"
LETTERS_DIR = OUTPUT_DIR / "lettere"
TEMPLATES_DIR = ROOT / "templates"
LEADS_FILE = DATA_DIR / "attivita.json"
RICHIESTE_FILE = DATA_DIR / "richieste.json"   # richieste arrivate dalla pagina pubblica /cerca
PAGINA_FILE = DATA_DIR / "pagina.json"         # contatori della pagina pubblica (visite, ricerche)

_lock = threading.Lock()

# Stati possibili di un'attività, nell'ordine del flusso
STATI = ["trovata", "scritta", "inviata", "risposta"]


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def load_config() -> dict:
    with open(ROOT / "config.json", encoding="utf-8") as f:
        cfg = json.load(f)
    # Online: l'indirizzo pubblico del sito (es. https://shop-finder.onrender.com)
    pubblico = os.environ.get("SF_URL_PUBBLICO", "").strip().rstrip("/")
    if pubblico:
        cfg["url_base_anteprime"] = pubblico + "/p/"
    # Dati dello studio dalle variabili d'ambiente (restano private, fuori da GitHub)
    for campo, var in STUDIO_ENV.items():
        valore = os.environ.get(var, "").strip()
        if valore:
            cfg["studio"][campo] = valore
    # Senza un link esterno, l'informativa è la pagina /privacy del sito stesso
    privacy = str(cfg["studio"].get("url_informativa_privacy", ""))
    if pubblico and (not privacy or privacy.startswith("[")):
        cfg["studio"]["url_informativa_privacy"] = pubblico + "/privacy"
    return cfg


STUDIO_ENV = {
    "nome": "SF_STUDIO_NOME",
    "email": "SF_STUDIO_EMAIL",
    "url_informativa_privacy": "SF_STUDIO_PRIVACY_URL",
}


def dati_studio_mancanti(cfg: dict) -> list[str]:
    """Campi dello studio ancora vuoti o con il segnaposto [ ... ]."""
    # Indirizzo e partita IVA non servono: per scelta non compaiono nelle lettere
    etichette = {"nome": "nome", "email": "email",
                 "url_informativa_privacy": "link all'informativa privacy"}
    return [etichetta for campo, etichetta in etichette.items()
            if not cfg["studio"].get(campo) or str(cfg["studio"][campo]).startswith("[")]


def load_leads() -> list[dict]:
    if not LEADS_FILE.exists():
        return []
    with open(LEADS_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_leads(leads: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = LEADS_FILE.with_suffix(".tmp")
    with _lock:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(leads, f, ensure_ascii=False, indent=2)
        tmp.replace(LEADS_FILE)


def _leggi_json(path: Path, vuoto):
    if not path.exists():
        return vuoto
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return vuoto


def _scrivi_json(path: Path, dati) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def load_richieste() -> list[dict]:
    return _leggi_json(RICHIESTE_FILE, [])


def aggiorna_richieste(modifica) -> None:
    """modifica(lista) cambia la lista sul posto; lettura e scrittura avvengono sotto lo stesso lucchetto."""
    with _lock:
        richieste = _leggi_json(RICHIESTE_FILE, [])
        modifica(richieste)
        _scrivi_json(RICHIESTE_FILE, richieste[-2000:])


# Versione 2: contano solo i browser veri (niente bot, niente visite dello studio).
# I numeri della versione 1 (che contava anche i bot) vengono azzerati una volta.
VERSIONE_CONTATORI = 2


def _contatori_validi() -> dict:
    c = _leggi_json(PAGINA_FILE, {})
    if c.get("versione") != VERSIONE_CONTATORI:
        c = {"versione": VERSIONE_CONTATORI, "dal": now_iso()}
    return c


def azzera_contatori_vecchi() -> None:
    with _lock:
        c = _leggi_json(PAGINA_FILE, {})
        if c.get("versione") != VERSIONE_CONTATORI:
            _scrivi_json(PAGINA_FILE, _contatori_validi())


def conta_pagina(campo: str) -> None:
    with _lock:
        c = _contatori_validi()
        c[campo] = int(c.get(campo, 0)) + 1
        _scrivi_json(PAGINA_FILE, c)


def contatori_pagina() -> dict:
    c = _contatori_validi()
    dati = {k: int(c.get(k, 0)) for k in ("visite", "ricerche", "trovate", "anteprime_aperte")}
    dati["dal"] = c.get("dal", "")
    return dati


def normalizza(text: str) -> str:
    """Per la ricerca: minuscole, senza accenti né punteggiatura."""
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text or "attivita"


def motivo_non_recapitabile(lead: dict) -> str:
    """Perché una lettera non può partire per posta ("" se è recapitabile)."""
    if lead.get("non_recapitabile"):
        return "segnata a mano (es. lettera tornata indietro)"
    mancanti = [nome for nome, campo in (("via", "via"), ("numero civico", "civico"), ("CAP", "cap"))
                if not str(lead.get(campo, "")).strip()]
    if mancanti:
        return "manca " + ", ".join(mancanti)
    if not re.fullmatch(r"\d{5}", str(lead.get("cap", "")).strip()):
        return "CAP non valido"
    return ""


def counts(leads: list[dict]) -> dict:
    """Contatori del pannello: ogni stato include quelli successivi."""
    order = {s: i for i, s in enumerate(STATI)}
    attive = [l for l in leads if not l.get("opposizione")]
    def at_least(stato):
        return sum(1 for l in attive if order.get(l.get("stato"), -1) >= order[stato])
    return {
        "trovate": at_least("trovata"),
        "scritte": at_least("scritta"),
        "inviate": at_least("inviata"),
        "risposte": at_least("risposta"),
        "opposizioni": sum(1 for l in leads if l.get("opposizione") and not l.get("scaduta")),
        # Non ancora contattate: trovate o scritte, ma lettera non spedita
        "non_contattate": sum(1 for l in attive if l.get("stato") in ("trovata", "scritta")),
        "non_recapitabili": sum(1 for l in attive if l.get("stato") in ("trovata", "scritta")
                                and motivo_non_recapitabile(l)),
    }
