"""Passo 1: TROVA le attività senza sito web su OpenStreetMap (Overpass API).

I dati di OpenStreetMap sono aperti (licenza ODbL, © OpenStreetMap contributors).
Attenzione: in OpenStreetMap un'attività senza il campo "website" potrebbe avere
comunque un sito non registrato sulla mappa. Va verificato prima dell'invio.
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from categories import categoria
from common import load_config, load_leads, now_iso, save_leads, slugify
from postcode import completa_cap

OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
USER_AGENT = "shop-finder/0.1 (uso locale; contatto: vedi config)"


def build_query(cfg: dict) -> str:
    citta = cfg["citta"].replace('"', "")
    filtri = '["name"][!"website"][!"contact:website"][!"url"]'
    if cfg.get("escludi_catene", True):
        filtri += '[!"brand"][!"brand:wikidata"]'
    if cfg.get("richiedi_indirizzo_completo", True):
        filtri += '["addr:street"]["addr:housenumber"]'
    cat = cfg.get("categorie", {})
    parti = []
    if cat.get("negozi", True):
        parti.append(f'nwr(area.a)["shop"]{filtri};')
    if cat.get("bar_ristoranti", True):
        parti.append(f'nwr(area.a)["amenity"~"^(cafe|bar|pub|restaurant|fast_food|ice_cream)$"]{filtri};')
    if cat.get("artigiani", True):
        parti.append(f'nwr(area.a)["craft"]{filtri};')
    limite = 2000  # tetto tecnico; quante aggiungerne per ogni START lo decide "max_attivita"
    return (
        "[out:json][timeout:90];\n"
        f'area["boundary"="administrative"]["admin_level"="8"]["name"="{citta}"]->.a;\n'
        "(\n  " + "\n  ".join(parti) + "\n);\n"
        f"out tags center {limite};"
    )


def fetch(query: str) -> list[dict]:
    """Prova il server principale di Overpass e, se è sovraccarico, un server alternativo pubblico."""
    data = urllib.parse.urlencode({"data": query}).encode()
    ultimo_errore = None
    for url in OVERPASS_URLS:
        for tentativo in range(2):
            req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT})
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    return json.load(resp).get("elements", [])
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
                ultimo_errore = e
                time.sleep(3 * (tentativo + 1))
    raise RuntimeError(f"i server di OpenStreetMap non rispondono ({ultimo_errore}). Riprova tra qualche minuto.")


def to_lead(el: dict, cfg: dict) -> dict:
    t = el.get("tags", {})
    nome_cat, _, _ = categoria(t)
    lat = el.get("lat") or el.get("center", {}).get("lat")
    lon = el.get("lon") or el.get("center", {}).get("lon")
    osm_id = f'{el["type"]}/{el["id"]}'
    return {
        "id": osm_id,
        "slug": slugify(f'{t.get("name", "")}-{el["id"]}'),
        "nome": t.get("name", ""),
        "categoria": nome_cat,
        "tags": t,
        "via": t.get("addr:street", ""),
        "civico": t.get("addr:housenumber", ""),
        "cap": t.get("addr:postcode", ""),
        "citta": t.get("addr:city", cfg["citta"]),
        "telefono": t.get("phone") or t.get("contact:phone", ""),
        # Email pubblicata dall'attività su OpenStreetMap (solo consultazione: niente offerte senza consenso)
        "email": t.get("email") or t.get("contact:email", ""),
        "orari": t.get("opening_hours", ""),
        "facebook": t.get("contact:facebook") or t.get("facebook", ""),
        "lat": lat,
        "lon": lon,
        "fonte": f"OpenStreetMap ({osm_id})",
        "zona": cfg["citta"],
        "stato": "trovata",
        "trovata_il": now_iso(),
        "sito_verificato_assente": False,
        "rpo_verificato": False,
        "opposizione": False,
    }


def run(cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    elements = fetch(build_query(cfg))
    leads = load_leads()
    known = {l["id"] for l in leads}
    nuove = 0
    massimo = int(cfg.get("max_attivita", 40))
    for el in elements:
        if nuove >= massimo:
            break
        lead = to_lead(el, cfg)
        if lead["id"] in known or not lead["nome"]:
            continue
        leads.append(lead)
        known.add(lead["id"])
        nuove += 1
    save_leads(leads)
    # CAP mancanti: stima dalla posizione sulla mappa (1 richiesta al secondo)
    cap_stimati = completa_cap(leads, cfg["citta"])
    save_leads(leads)
    return {"trovate_ora": nuove, "totale": len(leads), "risultati_mappa": len(elements),
            "cap_stimati": cap_stimati}


if __name__ == "__main__":
    if "--query" in sys.argv:
        print(build_query(load_config()))
    else:
        print(run())
