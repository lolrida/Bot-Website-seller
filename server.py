"""Pannello di controllo: START, contatori, anteprime, lettere e risposte.

Sul tuo computer:  python server.py   poi apri http://127.0.0.1:8765
Online (es. Render): il server legge la porta dalla variabile PORT e
richiede la password impostata in SF_PASSWORD.

Pagine pubbliche (senza password): le anteprime /p/... e l'invio del modulo
/api/risposta. Tutto il resto (pannello, lettere, comandi) è protetto.
"""
import base64
import json
import os
import re
import secrets
import shutil
import sys
import time
import traceback
from collections import defaultdict, deque
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import finder
import mailer
import writer
from urllib.parse import parse_qs, urlsplit

from common import (LETTERS_DIR, PREVIEWS_DIR, ROOT, TEMPLATES_DIR,
                    aggiorna_richieste, azzera_contatori_vecchi, conta_pagina, contatori_pagina, counts,
                    dati_studio_mancanti, load_config, load_leads, load_richieste,
                    motivo_non_recapitabile, normalizza, now_iso, save_leads)

SLUG_RE = re.compile(r"^[a-z0-9-]{1,120}$")
DASHBOARD = ROOT / "dashboard" / "index.html"

UTENTE = os.environ.get("SF_UTENTE", "admin")
PASSWORD = os.environ.get("SF_PASSWORD", "")
ONLINE = bool(os.environ.get("PORT"))

# Limite di invii del modulo pubblico: massimo 10 all'ora per indirizzo IP
_invii = defaultdict(deque)
LIMITE_INVII, FINESTRA = 10, 3600
# Ricerche sulla pagina pubblica /cerca: massimo 120 all'ora per indirizzo IP
_ricerche = defaultdict(deque)
LIMITE_RICERCHE = 120
# Visite della pagina pubblica: le segnala il browser (i bot di solito non eseguono JavaScript)
_visite = defaultdict(deque)
LIMITE_VISITE = 20
BOT_RE = re.compile(r"bot|crawl|spider|slurp|preview|fetch|scan|curl|wget|python|go-http|java/|headless|"
                    r"lighthouse|monitor|facebookexternalhit|whatsapp|telegram|discord|skype|embed", re.I)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _troppe(registro: dict, ip: str, limite: int) -> bool:
    adesso, coda = time.time(), registro[ip]
    while coda and adesso - coda[0] > FINESTRA:
        coda.popleft()
    if len(coda) >= limite:
        return True
    coda.append(adesso)
    return False


def pagina_pubblica(nome_modello: str, cfg: dict) -> bytes:
    """Pagine del sito dello studio: home/cerca e privacy."""
    studio, offerta = cfg["studio"], cfg["offerta"]
    valori = {
        "citta": cfg["citta"], "studio_nome": studio["nome"], "studio_email": studio["email"],
        "slogan": studio.get("slogan", ""),
        "url_informativa": studio["url_informativa_privacy"],
        "prezzo_realizzazione": offerta["prezzo_realizzazione"],
        "prezzo_mensile": offerta["prezzo_mensile"], "giorni_consegna": offerta["giorni_consegna"],
    }
    tpl = (TEMPLATES_DIR / nome_modello).read_text(encoding="utf-8")
    return writer.render(tpl, valori).encode("utf-8")


def e_dominio_studio(host: str) -> bool:
    """True sul dominio dello studio (es. sumisuraweb.live): lì la home è il sito pubblico.
    Sull'indirizzo di Render e sul computer di casa la home resta il pannello."""
    host = host.split(":")[0].strip().lower()
    return bool(host) and not (host.endswith(".onrender.com") or host in ("127.0.0.1", "localhost", "[::1]"))


def link_pagina_pubblica(cfg: dict) -> str:
    origine = cfg["url_base_anteprime"].rsplit("/p/", 1)[0]
    host = origine.split("://", 1)[-1]
    return origine + ("/" if e_dominio_studio(host) else "/cerca")


def cerca_attivita(q: str, cfg: dict) -> list[dict]:
    """Attività della zona con anteprima pronta il cui nome contiene il testo cercato."""
    q = normalizza(q)
    if len(q) < 3:
        return []
    trovate = []
    for l in load_leads():
        if (l.get("zona", "Casalecchio di Reno") != cfg["citta"] or l.get("opposizione")
                or l.get("stato") not in ("scritta", "inviata", "risposta")
                or not SLUG_RE.match(l.get("slug", ""))
                or not (PREVIEWS_DIR / l["slug"] / "index.html").is_file()):
            continue
        nome = normalizza(l.get("nome", ""))
        if q in nome:
            trovate.append((0 if nome.startswith(q) else 1, {
                "nome": l["nome"], "categoria": l.get("categoria", ""),
                "indirizzo": f"{l.get('via', '')} {l.get('civico', '')}".strip(),
                "url": f"/p/{l['slug']}/?da=cerca",
            }))
    trovate.sort(key=lambda t: (t[0], t[1]["nome"].lower()))
    return [t[1] for t in trovate[:8]]


def summary(lead: dict) -> dict:
    keys = ["id", "slug", "nome", "categoria", "via", "civico", "cap", "citta", "telefono",
            "stato", "url_anteprima", "sito_verificato_assente", "rpo_verificato",
            "opposizione", "risposta", "facebook", "cap_stimato"]
    out = {k: lead.get(k) for k in keys}
    tags = lead.get("tags") or {}
    out["email_pubblica"] = lead.get("email") or tags.get("email") or tags.get("contact:email") or ""
    out["non_recapitabile"] = bool(lead.get("non_recapitabile"))
    out["motivo_non_recapitabile"] = motivo_non_recapitabile(lead)
    return out


def pronte_da_stampare(leads: list[dict], zona: str) -> list[dict]:
    """Lettere scritte, con entrambe le verifiche e indirizzo completo."""
    return [l for l in leads
            if l.get("zona", "Casalecchio di Reno") == zona and l.get("stato") == "scritta"
            and not l.get("opposizione") and l.get("sito_verificato_assente")
            and l.get("rpo_verificato") and not motivo_non_recapitabile(l)]


class Handler(BaseHTTPRequestHandler):
    server_version = "ShopFinder/0.2"

    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.log_date_time_string(), fmt % args), flush=True)

    # --- utilità ---
    def _da_contare(self) -> bool:
        """Esclude dai contatori i bot e le visite dello studio (io=1, impostato dal pannello)."""
        if "io=1" in (urlsplit(self.path).query or ""):
            return False
        ua = self.headers.get("User-Agent", "")
        return bool(ua) and "Mozilla/" in ua and not BOT_RE.search(ua)

    def _ip(self) -> str:
        # L'ultimo indirizzo è quello visto dal proxy del servizio online (non falsificabile dal visitatore)
        return (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[-1].strip()

    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj, extra: dict | None = None):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8", extra)

    def _file(self, path: Path, extra: dict | None = None):
        if not path.is_file():
            return self._json(404, {"errore": "non trovato"})
        self._send(200, path.read_bytes(), "text/html; charset=utf-8", extra)

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n > 20_000:
            raise ValueError("richiesta troppo grande")
        raw = self.rfile.read(n) if n else b"{}"
        return json.loads(raw or b"{}")

    def _autorizzato(self) -> bool:
        if not PASSWORD:
            return True  # uso solo locale, senza password
        h = self.headers.get("Authorization", "")
        if not h.startswith("Basic "):
            return False
        try:
            utente, _, pw = base64.b64decode(h[6:]).decode("utf-8").partition(":")
        except Exception:
            return False
        return secrets.compare_digest(utente, UTENTE) and secrets.compare_digest(pw, PASSWORD)

    def _chiedi_password(self):
        self._send(401, "Accesso riservato".encode(), "text/plain; charset=utf-8",
                   {"WWW-Authenticate": 'Basic realm="Shop Finder", charset="UTF-8"'})

    CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Methods": "POST, OPTIONS"}
    PRIVATO = {"X-Frame-Options": "DENY", "Cache-Control": "no-store"}

    def do_OPTIONS(self):
        self._send(204, b"", "text/plain", self.CORS)

    # --- GET ---
    def do_GET(self):
        path = self.path.split("?", 1)[0]

        # Pagine pubbliche
        if path == "/robots.txt":
            return self._send(200, b"User-agent: *\nAllow: /$\nAllow: /cerca\nAllow: /privacy\nDisallow: /\n",
                              "text/plain")
        home_pubblica = path in ("/", "/index.html") and e_dominio_studio(self.headers.get("Host", ""))
        if path in ("/cerca", "/cerca/") or home_pubblica:
            # La visita non si conta qui: la segnala la pagina stessa con POST /api/visita
            return self._send(200, pagina_pubblica("cerca.html", load_config()), "text/html; charset=utf-8",
                              {"Cache-Control": "no-cache"})
        if path in ("/privacy", "/privacy/"):
            return self._send(200, pagina_pubblica("privacy.html", load_config()), "text/html; charset=utf-8",
                              {"Cache-Control": "no-cache"})
        if path == "/api/cerca":
            if _troppe(_ricerche, self._ip(), LIMITE_RICERCHE):
                return self._json(429, {"errore": "troppe ricerche, riprova più tardi"})
            q = (parse_qs(urlsplit(self.path).query).get("q") or [""])[0][:80]
            risultati = cerca_attivita(q, load_config())
            if len(normalizza(q)) >= 3 and self._da_contare():
                conta_pagina("ricerche")
                if risultati:
                    conta_pagina("trovate")
            return self._json(200, {"risultati": risultati}, {"Cache-Control": "no-store"})
        m = re.match(r"^/p/([^/]+)/?$", path)
        if m and SLUG_RE.match(m.group(1)):
            if "da=cerca" in self.path and self._da_contare():
                conta_pagina("anteprime_aperte")
            return self._file(PREVIEWS_DIR / m.group(1) / "index.html", {"X-Robots-Tag": "noindex, nofollow"})

        # Da qui in poi serve la password
        if not self._autorizzato():
            return self._chiedi_password()
        if path in ("/", "/index.html", "/pannello", "/pannello/"):
            return self._file(DASHBOARD, self.PRIVATO)
        if path == "/api/stato":
            cfg = load_config()
            # Mostra solo le attività della zona attuale (quelle vecchie restano salvate)
            leads = [l for l in load_leads() if l.get("zona", "Casalecchio di Reno") == cfg["citta"]]
            return self._json(200, {
                "contatori": counts(leads),
                "attivita": [summary(l) for l in leads if not l.get("opposizione")],
                "citta": cfg["citta"],
                "studio_mancanti": dati_studio_mancanti(cfg),
                "offerta": cfg["offerta"],
                "pronte_da_stampare": len(pronte_da_stampare(leads, cfg["citta"])),
                "email_configurata": mailer.configurato(),
                "pagina": {**contatori_pagina(),
                           "url": link_pagina_pubblica(cfg),
                           "richieste": list(reversed(load_richieste()))[:50]},
            }, self.PRIVATO)
        if path == "/lettere/stampa":
            cfg = load_config()
            pronte = pronte_da_stampare(load_leads(), cfg["citta"])
            if not pronte:
                testo = ("<!doctype html><meta charset='utf-8'><body style='font:16px system-ui;padding:40px'>"
                         "<h2>Nessuna lettera pronta</h2><p>Una lettera è pronta quando ha entrambe le spunte "
                         "(nessun sito, Registro ok) e un indirizzo completo di CAP.</p></body>")
                return self._send(200, testo.encode("utf-8"), "text/html; charset=utf-8", self.PRIVATO)
            return self._send(200, writer.lettere_insieme(pronte, cfg).encode("utf-8"),
                              "text/html; charset=utf-8", self.PRIVATO)
        m = re.match(r"^/lettere/([^/]+)\.html$", path)
        if m and SLUG_RE.match(m.group(1)):
            return self._file(LETTERS_DIR / f"{m.group(1)}.html", self.PRIVATO)
        return self._json(404, {"errore": "non trovato"})

    # --- POST ---
    def do_POST(self):
        path = self.path.split("?", 1)[0]
        try:
            data = self._body()
        except Exception:
            return self._json(400, {"errore": "dati non validi"})

        if path == "/api/risposta":  # pubblico: modulo delle anteprime
            return self._risposta(data)
        if path == "/api/richiesta":  # pubblico: modulo della pagina /cerca
            return self._richiesta(data)
        if path == "/api/visita":  # pubblico: la pagina segnala una visita da browser
            if self._da_contare() and not _troppe(_visite, self._ip(), LIMITE_VISITE):
                conta_pagina("visite")
            return self._send(204, b"", "text/plain", {"Cache-Control": "no-store"})

        if not self._autorizzato():
            return self._chiedi_password()

        if path == "/api/start":
            try:
                pulisci_scaduti()
                trovate = finder.run()
                scritte = writer.run()
                return self._json(200, {"ok": True, **trovate, **scritte})
            except Exception as e:
                traceback.print_exc()
                return self._json(502, {"ok": False, "errore": f"Ricerca non riuscita: {e}"})

        if path == "/api/verifica":
            campo = data.get("campo")
            if campo not in ("sito_verificato_assente", "rpo_verificato", "non_recapitabile"):
                return self._json(400, {"errore": "campo non valido"})
            leads = load_leads()
            for l in leads:
                if l["id"] == data.get("id"):
                    l[campo] = bool(data.get("valore"))
            save_leads(leads)
            return self._json(200, {"ok": True})

        if path == "/api/segna-inviate":
            ids = set(data.get("ids") or [])
            leads = load_leads()
            segnate, saltate = 0, []
            for l in leads:
                if l["id"] not in ids or l["stato"] != "scritta" or l.get("opposizione"):
                    continue
                if not (l.get("sito_verificato_assente") and l.get("rpo_verificato")) or motivo_non_recapitabile(l):
                    saltate.append(l["nome"])
                    continue
                l["stato"] = "inviata"
                l["inviata_il"] = now_iso()
                segnate += 1
            save_leads(leads)
            return self._json(200, {"ok": True, "segnate": segnate, "saltate_mancano_verifiche": saltate})

        return self._json(404, {"errore": "non trovato"})

    def _risposta(self, data: dict):
        # Campo trappola invisibile: lo compilano solo i programmi automatici di spam
        if data.get("sito_web"):
            return self._json(200, {"ok": True}, self.CORS)
        if _troppe(_invii, self._ip(), LIMITE_INVII):
            return self._json(429, {"errore": "troppi invii, riprova più tardi"}, self.CORS)

        leads = load_leads()
        lead = next((l for l in leads if l["id"] == data.get("id")), None)
        if not lead:
            return self._json(404, {"errore": "attività non trovata"}, self.CORS)
        if data.get("tipo") == "opposizione":
            # Teniamo solo l'identificativo, per non ricontattare mai più l'attività.
            slug = lead.get("slug", "")
            lead.clear()
            lead.update({"id": data["id"], "stato": "opposizione", "opposizione": True,
                         "opposizione_il": now_iso()})
            if SLUG_RE.match(slug):
                shutil.rmtree(PREVIEWS_DIR / slug, ignore_errors=True)
                (LETTERS_DIR / f"{slug}.html").unlink(missing_ok=True)
            save_leads(leads)
            return self._json(200, {"ok": True}, self.CORS)
        if not data.get("privacy"):
            return self._json(400, {"errore": "consenso privacy mancante"}, self.CORS)
        # Una sola email automatica per attività: evita che il modulo venga usato per inviare spam
        gia_inviata = (lead.get("risposta") or {}).get("email_auto")
        lead["stato"] = "risposta"
        lead["risposta"] = {
            "nome": str(data.get("nome", ""))[:120],
            "email": str(data.get("email", ""))[:160],
            "telefono": str(data.get("telefono", ""))[:40],
            "consenso_privacy": True,
            "il": now_iso(),
            "email_auto": gia_inviata or "in invio",
        }
        save_leads(leads)
        if not gia_inviata:
            lead_id = lead["id"]

            def al_termine(stato: str):
                tutte = load_leads()
                for l in tutte:
                    if l["id"] == lead_id and l.get("risposta"):
                        l["risposta"]["email_auto"] = stato
                save_leads(tutte)

            mailer.gestisci_risposta(dict(lead), dict(lead["risposta"]), load_config(), al_termine)
        return self._json(200, {"ok": True}, self.CORS)


    def _richiesta(self, data: dict):
        if data.get("sito_web"):  # campo trappola anti-spam
            return self._json(200, {"ok": True})
        if _troppe(_invii, self._ip(), LIMITE_INVII):
            return self._json(429, {"errore": "troppi invii, riprova più tardi"})
        campi = {"attivita": 120, "nome": 120, "email": 160, "telefono": 40, "messaggio": 1000}
        r = {k: str(data.get(k, "")).strip()[:n] for k, n in campi.items()}
        if not r["attivita"]:
            return self._json(400, {"errore": "scrivi il nome della tua attività"})
        if not (EMAIL_RE.match(r["email"]) or len(re.sub(r"\D", "", r["telefono"])) >= 6):
            return self._json(400, {"errore": "lascia un'email o un numero di telefono validi"})
        if not data.get("privacy"):
            return self._json(400, {"errore": "consenso privacy mancante"})
        r.update({"id": secrets.token_hex(6), "il": now_iso(), "consenso_privacy": True,
                  "email_auto": "in invio"})
        aggiorna_richieste(lambda lista: lista.append(r))

        def al_termine(stato: str):
            def segna(lista):
                for x in lista:
                    if x.get("id") == r["id"]:
                        x["email_auto"] = stato
            aggiorna_richieste(segna)

        mailer.gestisci_richiesta(dict(r), load_config(), al_termine)
        return self._json(200, {"ok": True})


def pulisci_scaduti() -> dict:
    """Tempi di conservazione promessi nell'informativa privacy (/privacy):
    - attività senza risposta: dopo 12 mesi si cancellano anteprima, lettera e dati
      (resta solo l'identificativo, così START non la ritrova e non la ricontatta);
    - richieste dei moduli: dopo 24 mesi."""
    adesso = datetime.now()
    leads, cancellate = load_leads(), 0
    for l in leads:
        if l.get("opposizione") or l.get("scaduta") or l.get("risposta") or l.get("stato") == "risposta":
            continue
        try:
            trovata = datetime.fromisoformat(l.get("trovata_il", ""))
        except ValueError:
            continue
        if adesso - trovata > timedelta(days=365):
            slug, ident = l.get("slug", ""), l.get("id", "")
            l.clear()
            l.update({"id": ident, "stato": "scaduta", "scaduta": True, "opposizione": True,
                      "scaduta_il": now_iso()})
            if SLUG_RE.match(slug):
                shutil.rmtree(PREVIEWS_DIR / slug, ignore_errors=True)
                (LETTERS_DIR / f"{slug}.html").unlink(missing_ok=True)
            cancellate += 1
    if cancellate:
        save_leads(leads)

    limite = adesso - timedelta(days=730)
    tolte = {"n": 0}

    def tieni_recenti(lista):
        vecchie = [r for r in lista if (r.get("il") or "") < limite.isoformat(timespec="seconds")]
        tolte["n"] = len(vecchie)
        lista[:] = [r for r in lista if r not in vecchie]

    aggiorna_richieste(tieni_recenti)
    return {"attivita_cancellate": cancellate, "richieste_cancellate": tolte["n"]}


def main():
    if ONLINE and not PASSWORD:
        sys.exit("ERRORE: online serve una password. Imposta la variabile SF_PASSWORD.")
    cfg = load_config()
    try:
        print("Pulizia dati scaduti:", pulisci_scaduti(), flush=True)
        azzera_contatori_vecchi()
    except Exception:
        traceback.print_exc()
    # Dati dello studio o indirizzo cambiati? Ricrea anteprime e lettere con i valori attuali.
    try:
        if load_leads():
            print("Aggiornamento di anteprime e lettere:", writer.run(cfg, rigenera=True), flush=True)
    except Exception:
        traceback.print_exc()
    host = "0.0.0.0" if ONLINE else "127.0.0.1"
    port = int(os.environ.get("PORT") or cfg.get("porta_pannello", 8765))
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"Pannello attivo su http://{'127.0.0.1' if not ONLINE else host}:{port}"
          f"{'  (protetto da password)' if PASSWORD else ''}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
