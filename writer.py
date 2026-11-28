"""Passo 2: SCRIVE per ogni attività trovata un'anteprima del sito e una lettera.

Tutto è generato da modelli: nessun dato viene inviato a servizi esterni.
"""
import html
import json
import re
import sys
from datetime import date
from urllib.parse import quote_plus, urlsplit

from categories import GRUPPI, TEMI, categoria
from common import (LETTERS_DIR, PREVIEWS_DIR, TEMPLATES_DIR, load_config,
                    load_leads, now_iso, save_leads)

GIORNI = {"Mo": "Lun", "Tu": "Mar", "We": "Mer", "Th": "Gio", "Fr": "Ven",
          "Sa": "Sab", "Su": "Dom", "PH": "Festivi"}
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]

# Icone a linea (24x24), disegnate per questo progetto
ICONE = {
    "coffee": '<path d="M17 8h1a4 4 0 0 1 0 8h-1"/><path d="M3 8h14v9a4 4 0 0 1-4 4H7a4 4 0 0 1-4-4Z"/><path d="M6 2v2M10 2v2M14 2v2"/>',
    "utensils": '<path d="M3 2v7a2 2 0 0 0 2 2h4a2 2 0 0 0 2-2V2"/><path d="M7 2v20"/><path d="M21 15V2a5 5 0 0 0-5 5v6a2 2 0 0 0 2 2h3Zm0 0v7"/>',
    "bag": '<path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z"/><path d="M3 6h18"/><path d="M16 10a4 4 0 0 1-8 0"/>',
    "cake": '<path d="M20 21v-8a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8"/><path d="M4 16s.5-1 2-1 2.5 2 4 2 2.5-2 4-2 2.5 2 4 2 2-1 2-1"/><path d="M2 21h20"/><path d="M7 8v3M12 8v3M17 8v3"/><path d="M7 4h.01M12 4h.01M17 4h.01"/>',
    "basket": '<path d="m5 11 4-7M19 11l-4-7"/><path d="M2 11h20"/><path d="m3.5 11 1.6 7.4a2 2 0 0 0 2 1.6h9.8a2 2 0 0 0 2-1.6l1.7-7.4"/><path d="M9 15v2M12 15v2M15 15v2"/>',
    "sparkle": '<path d="M12 3l1.9 5.8L20 10.7l-6.1 1.9L12 18.5l-1.9-5.9L4 10.7l6.1-1.9Z"/><path d="M19 3v4M17 5h4"/>',
    "tag": '<path d="M12.6 2.6A2 2 0 0 0 11.2 2H4a2 2 0 0 0-2 2v7.2a2 2 0 0 0 .6 1.4l8.7 8.7a2.4 2.4 0 0 0 3.4 0l6.6-6.6a2.4 2.4 0 0 0 0-3.4Z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
    "flower": '<circle cx="12" cy="7.5" r="3"/><circle cx="7.5" cy="12" r="3"/><circle cx="16.5" cy="12" r="3"/><circle cx="12" cy="16.5" r="3"/><circle cx="12" cy="12" r="1.2"/>',
    "store": '<path d="M3 9l1.5-5h15L21 9"/><path d="M4 9v11h16V9"/><path d="M3 9h18"/><path d="M9 20v-6h6v6"/>',
    "wrench": '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.8-3.8a6 6 0 0 1-7.9 7.9l-6.9 6.9a2.1 2.1 0 0 1-3-3l6.9-6.9a6 6 0 0 1 7.9-7.9Z"/>',
    "scissors": '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4 8.1 15.9M14.5 14.5 20 20M8.1 8.1 12 12"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "leaf": '<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 2 4.2 2 8 0 5.5-4.8 10-10 10Z"/><path d="M2 21c0-3 1.9-5.4 5.1-6"/>',
    "heart": '<path d="M19 14c1.5-1.5 3-3.2 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.8 0-3 .5-4.5 2-1.5-1.5-2.7-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4 3 5.5l7 7Z"/>',
    "flame": '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.4-.5-2-1-3-1.1-2.1-.2-4 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.2.4-2.3 1-3.2.3 1.6 1.1 2.7 2.5 2.7Z"/>',
    "glass": '<path d="M8 22h8M12 15v7"/><path d="M6 2h12l-1 7a5 5 0 0 1-10 0Z"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    "phone": '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2Z"/>',
    "pin": '<path d="M20 10c0 5-5.5 10.2-7.4 11.8a1 1 0 0 1-1.2 0C9.5 20.2 4 15 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/>',
    "gift": '<rect x="3" y="8" width="18" height="4" rx="1"/><path d="M12 8v13M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7"/><path d="M7.5 8a2.5 2.5 0 0 1 0-5C10 3 12 8 12 8s2-5 4.5-5a2.5 2.5 0 0 1 0 5"/>',
    "shield": '<path d="M20 13c0 5-3.5 7.5-7.7 9a1 1 0 0 1-.7 0C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.2-2.7a1.2 1.2 0 0 1 1.5 0C14.5 3.8 17 5 19 5a1 1 0 0 1 1 1Z"/>',
}

FONT_URL = {
    "caldo": "https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600&family=Inter:wght@400;500;600;700&display=swap",
    "elegante": "https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500;600&family=Jost:wght@400;500;600;700&display=swap",
    "moderno": "https://fonts.googleapis.com/css2?family=DM+Serif+Display&family=DM+Sans:wght@400;500;700&display=swap",
    "deciso": "https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;500;600;700&display=swap",
}
PESO_TITOLO = {"caldo": 600, "elegante": 600, "moderno": 400, "deciso": 700}

DIDASCALIE = {
    "bar": ["Il bancone", "La colazione", "Le persone", "I dettagli", "L'aperitivo"],
    "ristorante": ["La sala", "I piatti", "La cucina", "La cantina", "I dettagli"],
    "asporto": ["Il locale", "Il menu", "Pronto da portare via", "Gli ingredienti", "La squadra"],
    "dolci": ["Il laboratorio", "Le specialità", "Le torte", "Il banco", "Le persone"],
    "bottega": ["La bottega", "I prodotti", "Il banco", "Le specialità", "Le persone"],
    "bellezza": ["Il salone", "I trattamenti", "I prodotti", "Il relax", "Le persone"],
    "moda": ["Il negozio", "I nuovi arrivi", "Gli accessori", "I dettagli", "Le vetrine"],
    "fiori": ["Il negozio", "I bouquet", "Le piante", "Gli allestimenti", "I dettagli"],
    "negozio": ["Il negozio", "I prodotti", "Gli scaffali", "I dettagli", "Le persone"],
    "servizi": ["L'officina", "Il lavoro", "Gli strumenti", "La squadra", "I dettagli"],
    "artigiano": ["Il laboratorio", "Le creazioni", "Gli attrezzi", "I dettagli", "Le mani"],
}


def icon(nome: str) -> str:
    return f'<svg class="i" viewBox="0 0 24 24" aria-hidden="true">{ICONE.get(nome, ICONE["store"])}</svg>'


def render(template: str, values: dict) -> str:
    """{{chiave}} viene inserito con escape HTML, {{{chiave}}} così com'è."""
    template = re.sub(r"\{\{\{(\w+)\}\}\}", lambda m: str(values.get(m.group(1), "")), template)
    return re.sub(r"\{\{(\w+)\}\}", lambda m: html.escape(str(values.get(m.group(1), "")), quote=True), template)


def orari_html(osm_hours: str) -> str:
    """Versione di riserva (senza JavaScript o con orari complessi)."""
    if not osm_hours:
        return '<p style="color:var(--soft)">Orari in arrivo: li aggiungiamo insieme a te.</p>'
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
        rows.append(f"<tr><td>{html.escape(giorni)}</td><td>{html.escape(ore)}</td></tr>")
    return '<table class="hours">' + "".join(rows) + "</table>"


def blocchi(lead: dict, gruppo: dict, nome_gruppo: str) -> dict:
    esc = html.escape
    marquee = "".join(f"<span>{esc(p)}</span>" for p in gruppo["parole"]) * 2
    punti = "".join(
        f'<div class="point reveal d{i}"><div class="point-ic">{icon(ic)}</div>'
        f"<div><h3>{esc(t)}</h3><p>{esc(d)}</p></div></div>"
        for i, (ic, t, d) in enumerate(gruppo["punti"], 1))
    lista = "".join(
        f'<div class="item reveal d{i % 3 + 1}"><div class="n">{i:02d}</div><h3>{esc(t)}</h3><p>{esc(d)}</p></div>'
        for i, (t, d) in enumerate(gruppo["lista"], 1))
    galleria = "".join(
        f'<div class="tile t{i} reveal d{(i - 1) % 3 + 1}"><div class="big-ic">{icon(gruppo["icona"])}</div><span>{esc(c)}</span></div>'
        for i, c in enumerate(DIDASCALIE.get(nome_gruppo, DIDASCALIE["negozio"]), 1))
    return {"marquee": marquee, "punti": punti, "lista": lista, "galleria": galleria}


def values_for(lead: dict, cfg: dict) -> dict:
    nome_cat, nome_gruppo, colore = categoria(lead.get("tags", {}))
    gruppo = GRUPPI[nome_gruppo]
    tema_nome = gruppo["tema"]
    tema = TEMI[tema_nome]
    studio, offerta = cfg["studio"], cfg["offerta"]
    base = cfg["url_base_anteprime"].rstrip("/") + "/"
    origin = "{0.scheme}://{0.netloc}".format(urlsplit(base))
    lat, lon = lead.get("lat"), lead.get("lon")
    indirizzo = f"{lead['via']} {lead['civico']}, {lead['citta']}"
    link_mappa = (f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=18/{lat}/{lon}" if lat and lon
                  else f"https://www.openstreetmap.org/search?query={quote_plus(indirizzo)}")
    mappa = ""
    if lat and lon:
        bbox = f"{lon - 0.004},{lat - 0.0025},{lon + 0.004},{lat + 0.0025}"
        mappa = (f'<iframe title="Mappa" loading="lazy" referrerpolicy="no-referrer" '
                 f'src="https://www.openstreetmap.org/export/embed.html?bbox={bbox}&amp;layer=mapnik&amp;marker={lat},{lon}"></iframe>')

    tel = lead.get("telefono", "")
    tel_link = "tel:" + re.sub(r"[^\d+]", "", tel)
    esc = html.escape
    if tel:
        cta_principale = f'<a class="btn btn-brand" href="{esc(tel_link)}">{icon("phone")} Chiama ora</a>'
        nav_cta = f'<a class="btn btn-sm" href="{esc(tel_link)}">{icon("phone")} Chiama</a>'
        riga_tel = f'<div class="today-row">{icon("phone")}<a href="{esc(tel_link)}">{esc(tel)}</a></div>'
    else:
        cta_principale = f'<a class="btn btn-brand" href="#dove">{icon("clock")} Orari e indirizzo</a>'
        nav_cta = f'<a class="btn btn-sm" href="#dove">Vieni a trovarci</a>'
        riga_tel = ""

    oggi = date.today()
    v = {
        "id": lead["id"], "nome": lead["nome"],
        "categoria": nome_cat, "categoria_minuscolo": nome_cat.lower(),
        "frase": gruppo["frase"], "cta": gruppo["cta"], "titolo_lista": gruppo["titolo_lista"],
        "titolo_chi_siamo": f"Il tuo punto di riferimento a {lead['citta']}",
        "testo_chi_siamo": (f"{lead['nome']} ti aspetta in {lead['via']} {lead['civico']}, a {lead['citta']}. "
                            f"{gruppo['frase']} Passa a trovarci: ti accogliamo con il sorriso e con l'esperienza "
                            f"di chi fa questo lavoro con passione."),
        "colore": colore, "sfondo": tema["sfondo"], "scuro": tema["scuro"], "forma": tema["forma"],
        "font_titolo": tema["titolo"], "font_testo": tema["testo"], "font_url": FONT_URL[tema_nome],
        "peso_titolo": PESO_TITOLO[tema_nome],
        "icona": icon(gruppo["icona"]), "icona_pin": icon("pin"),
        "via": lead["via"], "civico": lead["civico"], "cap": lead["cap"], "citta": lead["citta"],
        "link_mappa": link_mappa, "mappa": mappa,
        "cta_principale": cta_principale, "nav_cta": nav_cta, "riga_telefono": riga_tel,
        "orari_html": orari_html(lead.get("orari", "")),
        # JSON dentro <script>: evitiamo che "</" possa chiudere il tag
        "orari_json": json.dumps(lead.get("orari", "")).replace("</", "<\\/"),
        # Per scelta, partita IVA e indirizzo dello studio non compaiono in lettere e anteprime
        "studio_nome": studio["nome"], "studio_email": studio["email"],
        "studio_telefono": studio["telefono"], "url_informativa": studio["url_informativa_privacy"],
        "prezzo_realizzazione": offerta["prezzo_realizzazione"], "prezzo_mensile": offerta["prezzo_mensile"],
        "giorni_consegna": offerta["giorni_consegna"],
        "url_anteprima": f"{base}{lead['slug']}/",
        "endpoint_risposte": origin + "/api/risposta",
        "citta_studio_data": f"{oggi.day} {MESI[oggi.month - 1]} {oggi.year}",
    }
    v.update(blocchi(lead, gruppo, nome_gruppo))
    return v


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


def lettere_insieme(leads: list[dict], cfg: dict | None = None) -> str:
    """Un'unica pagina con più lettere, una per foglio A4, pronta da stampare."""
    cfg = cfg or load_config()
    tpl = (TEMPLATES_DIR / "lettera.html").read_text(encoding="utf-8")
    testa, resto = tpl.split("<!--LETTERA-INIZIO-->")
    corpo, coda = resto.split("<!--LETTERA-FINE-->")
    lettere = "".join(render(corpo, values_for(l, cfg)) for l in leads)
    testa = re.sub(r"<title>.*?</title>", f"<title>Lettere da stampare ({len(leads)})</title>", testa)
    return testa + lettere + coda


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
