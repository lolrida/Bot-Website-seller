"""Passo 2: SCRIVE per ogni attività trovata un'anteprima del sito e una lettera.

Tutto è generato da modelli: nessun dato viene inviato a servizi esterni.
"""
import html
import re
import sys
from datetime import date
from urllib.parse import urlsplit

from categories import categoria
from common import (LETTERS_DIR, PREVIEWS_DIR, TEMPLATES_DIR, load_config,
                    load_leads, now_iso, save_leads)

GIORNI = {"Mo": "Lun", "Tu": "Mar", "We": "Mer", "Th": "Gio", "Fr": "Ven",
          "Sa": "Sab", "Su": "Dom", "PH": "Festivi"}
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]


def render(template: str, values: dict) -> str:
    """{{chiave}} viene inserito con escape HTML, {{{chiave}}} così com'è."""
    def raw(m):
        return str(values.get(m.group(1), ""))
    def esc(m):
        return html.escape(str(values.get(m.group(1), "")), quote=True)
    template = re.sub(r"\{\{\{(\w+)\}\}\}", raw, template)
    return re.sub(r"\{\{(\w+)\}\}", esc, template)


def orari_html(osm_hours: str) -> str:
    if not osm_hours:
        return '<p class="muted">Orari da inserire.</p><p class="sample">Su OpenStreetMap non risultano orari per questa attività.</p>'
    rows = []
    for part in osm_hours.split(";"):
        part = part.strip()
        if not part:
            continue
        for en, it in GIORNI.items():
            part = re.sub(rf"\b{en}\b", it, part)
        part = re.sub(r",\s*", ", ", part.replace("off", "chiuso"))
        m = re.match(r"^([A-Za-zàè, \-]+?)\s+(.+)$", part)
        giorni, ore = (m.group(1), m.group(2)) if m else ("", part)
        rows.append(f"<tr><td><strong>{html.escape(giorni)}</strong></td><td>{html.escape(ore)}</td></tr>")
    return '<table class="orari">' + "".join(rows) + "</table>"


def chi_siamo(lead: dict, frase: str) -> str:
    return (f"{lead['nome']} è un punto di riferimento a {lead['citta']} per chi cerca "
            f"{lead['categoria'].lower()}. {frase} Ti aspettiamo in {lead['via']} {lead['civico']}.")


def values_for(lead: dict, cfg: dict) -> dict:
    nome_cat, frase, colore = categoria(lead.get("tags", {}))
    studio = cfg["studio"]
    offerta = cfg["offerta"]
    base = cfg["url_base_anteprime"].rstrip("/") + "/"
    url_anteprima = f"{base}{lead['slug']}/"
    origin = "{0.scheme}://{0.netloc}".format(urlsplit(base))
    tel = lead.get("telefono", "")
    pulsante_tel = (f'<a class="btn btn-light" href="tel:{html.escape(tel.replace(" ", ""))}">'
                    f"Chiama {html.escape(tel)}</a>") if tel else ""
    oggi = date.today()
    return {
        "id": lead["id"],
        "nome": lead["nome"],
        "categoria": nome_cat,
        "categoria_minuscolo": nome_cat.lower(),
        "frase": frase,
        "colore": colore,
        "via": lead["via"], "civico": lead["civico"], "cap": lead["cap"], "citta": lead["citta"],
        "link_mappa": f"https://www.openstreetmap.org/?mlat={lead['lat']}&mlon={lead['lon']}#map=18/{lead['lat']}/{lead['lon']}",
        "pulsante_telefono": pulsante_tel,
        "orari_html": orari_html(lead.get("orari", "")),
        "testo_chi_siamo": chi_siamo(lead, frase),
        "studio_nome": studio["nome"], "studio_indirizzo": studio["indirizzo"],
        "studio_piva": studio["partita_iva"], "studio_email": studio["email"],
        "studio_telefono": studio["telefono"], "url_informativa": studio["url_informativa_privacy"],
        "prezzo_realizzazione": offerta["prezzo_realizzazione"],
        "prezzo_mensile": offerta["prezzo_mensile"],
        "giorni_consegna": offerta["giorni_consegna"],
        "url_anteprima": url_anteprima,
        "endpoint_risposte": origin + "/api/risposta",
        "citta_studio_data": f"{oggi.day} {MESI[oggi.month - 1]} {oggi.year}",
    }


def write_one(lead: dict, cfg: dict, tpl_preview: str, tpl_letter: str) -> None:
    v = values_for(lead, cfg)
    out_dir = PREVIEWS_DIR / lead["slug"]
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "index.html").write_text(render(tpl_preview, v), encoding="utf-8")
    LETTERS_DIR.mkdir(parents=True, exist_ok=True)
    (LETTERS_DIR / f"{lead['slug']}.html").write_text(render(tpl_letter, v), encoding="utf-8")
    lead["url_anteprima"] = v["url_anteprima"]
    if lead["stato"] == "trovata":
        lead["stato"] = "scritta"
        lead["scritta_il"] = now_iso()


def run(cfg: dict | None = None, rigenera: bool = False) -> dict:
    cfg = cfg or load_config()
    tpl_preview = (TEMPLATES_DIR / "anteprima.html").read_text(encoding="utf-8")
    tpl_letter = (TEMPLATES_DIR / "lettera.html").read_text(encoding="utf-8")
    leads = load_leads()
    scritte = 0
    for lead in leads:
        if lead.get("opposizione"):
            continue
        if lead["stato"] == "trovata" or rigenera:
            write_one(lead, cfg, tpl_preview, tpl_letter)
            scritte += 1
    save_leads(leads)
    return {"scritte_ora": scritte}


if __name__ == "__main__":
    print(run(rigenera="--rigenera" in sys.argv))
