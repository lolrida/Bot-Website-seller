"""Pannello di controllo locale: START, contatori, anteprime, lettere e risposte.

Avvio:  python server.py   poi apri http://127.0.0.1:8765
Il server ascolta solo su questo computer (127.0.0.1).
"""
import json
import re
import shutil
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import finder
import writer
from common import (LETTERS_DIR, PREVIEWS_DIR, ROOT, counts, load_config,
                    load_leads, now_iso, save_leads)

SLUG_RE = re.compile(r"^[a-z0-9-]{1,120}$")
DASHBOARD = ROOT / "dashboard" / "index.html"


def summary(lead: dict) -> dict:
    keys = ["id", "slug", "nome", "categoria", "via", "civico", "cap", "citta", "telefono",
            "stato", "url_anteprima", "sito_verificato_assente", "rpo_verificato",
            "opposizione", "risposta", "facebook"]
    return {k: lead.get(k) for k in keys}


class Handler(BaseHTTPRequestHandler):
    server_version = "ShopFinder/0.1"

    def log_message(self, fmt, *args):  # log sintetico
        print("[%s] %s" % (self.log_date_time_string(), fmt % args))

    # --- risposte HTTP ---
    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _file(self, path: Path):
        if not path.is_file():
            return self._json(404, {"errore": "non trovato"})
        self._send(200, path.read_bytes(), "text/html; charset=utf-8")

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n > 20_000:
            raise ValueError("richiesta troppo grande")
        raw = self.rfile.read(n) if n else b"{}"
        return json.loads(raw or b"{}")

    def do_OPTIONS(self):
        self._send(204, b"", "text/plain")

    # --- GET ---
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            return self._file(DASHBOARD)
        if path == "/api/stato":
            cfg = load_config()
            leads = load_leads()
            return self._json(200, {
                "contatori": counts(leads),
                "attivita": [summary(l) for l in leads if not l.get("opposizione")],
                "citta": cfg["citta"],
                "studio_configurato": not cfg["studio"]["nome"].startswith("["),
            })
        m = re.match(r"^/p/([^/]+)/?$", path)
        if m and SLUG_RE.match(m.group(1)):
            return self._file(PREVIEWS_DIR / m.group(1) / "index.html")
        m = re.match(r"^/lettere/([^/]+)\.html$", path)
        if m and SLUG_RE.match(m.group(1)):
            return self._file(LETTERS_DIR / f"{m.group(1)}.html")
        return self._json(404, {"errore": "non trovato"})

    # --- POST ---
    def do_POST(self):
        path = self.path.split("?", 1)[0]
        try:
            data = self._body()
        except Exception:
            return self._json(400, {"errore": "dati non validi"})

        if path == "/api/start":
            try:
                trovate = finder.run()
                scritte = writer.run()
                return self._json(200, {"ok": True, **trovate, **scritte})
            except Exception as e:
                traceback.print_exc()
                return self._json(502, {"ok": False, "errore": f"Ricerca non riuscita: {e}"})

        if path == "/api/verifica":
            campo = data.get("campo")
            if campo not in ("sito_verificato_assente", "rpo_verificato"):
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
                if not (l.get("sito_verificato_assente") and l.get("rpo_verificato")):
                    saltate.append(l["nome"])
                    continue
                l["stato"] = "inviata"
                l["inviata_il"] = now_iso()
                segnate += 1
            save_leads(leads)
            return self._json(200, {"ok": True, "segnate": segnate, "saltate_mancano_verifiche": saltate})

        if path == "/api/risposta":
            leads = load_leads()
            lead = next((l for l in leads if l["id"] == data.get("id")), None)
            if not lead:
                return self._json(404, {"errore": "attività non trovata"})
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
                return self._json(200, {"ok": True})
            if not data.get("privacy"):
                return self._json(400, {"errore": "consenso privacy mancante"})
            lead["stato"] = "risposta"
            lead["risposta"] = {
                "nome": str(data.get("nome", ""))[:120],
                "email": str(data.get("email", ""))[:160],
                "telefono": str(data.get("telefono", ""))[:40],
                "consenso_privacy": True,
                "il": now_iso(),
            }
            save_leads(leads)
            return self._json(200, {"ok": True})

        return self._json(404, {"errore": "non trovato"})


def main():
    cfg = load_config()
    port = int(cfg.get("porta_pannello", 8765))
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Pannello attivo su http://127.0.0.1:{port}  (Ctrl+C per fermare)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
