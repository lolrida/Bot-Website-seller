"""Stima del CAP con Nominatim, il servizio di ricerca indirizzi di OpenStreetMap.

Per ogni attività senza CAP fa due ricerche:
  1. per indirizzo (via + numero + città);
  2. per posizione sulla mappa (latitudine e longitudine).
Se i due risultati coincidono il CAP è "confermato"; se sono diversi è "incerto"
(si usa quello trovato per indirizzo); se ne esiste uno solo è "stimato".

Regole d'uso di Nominatim: al massimo 1 richiesta al secondo, nessun uso massivo.
"""
import json
import re
import time
import urllib.parse
import urllib.request

BASE = "https://nominatim.openstreetmap.org"
HEADERS = {"User-Agent": "shop-finder/0.3 (stima CAP per lettere, uso occasionale)",
           "Accept-Language": "it"}
PAUSA = 1.1  # secondi tra una richiesta e l'altra
_ultima = 0.0


def _get(path: str, params: dict):
    global _ultima
    attesa = PAUSA - (time.time() - _ultima)
    if attesa > 0:
        time.sleep(attesa)
    url = f"{BASE}/{path}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=20) as resp:
            return json.load(resp)
    except Exception:
        return None
    finally:
        _ultima = time.time()


def _cap(address: dict) -> str | None:
    cap = str(address.get("postcode", "")).strip()
    return cap if address.get("country_code") == "it" and re.fullmatch(r"\d{5}", cap) else None


def cap_da_indirizzo(via: str, civico: str, citta: str) -> str | None:
    numero = re.match(r"\d+", civico or "")
    res = _get("search", {"street": f"{numero.group(0) + ' ' if numero else ''}{via}", "city": citta,
                          "country": "it", "format": "jsonv2", "addressdetails": 1, "limit": 1})
    return _cap(res[0].get("address", {})) if res else None


def cap_da_posizione(lat: float, lon: float) -> str | None:
    res = _get("reverse", {"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 18, "addressdetails": 1})
    return _cap(res.get("address", {})) if isinstance(res, dict) else None


def stima_cap(lead: dict) -> tuple[str | None, str]:
    """Restituisce (CAP, affidabilità): confermato, incerto, stimato o mancante."""
    da_indirizzo = cap_da_indirizzo(lead.get("via", ""), lead.get("civico", ""), lead.get("citta", ""))
    da_posizione = cap_da_posizione(lead["lat"], lead["lon"]) if lead.get("lat") and lead.get("lon") else None
    if da_indirizzo and da_posizione:
        return da_indirizzo, ("confermato" if da_indirizzo == da_posizione else "incerto")
    if da_indirizzo or da_posizione:
        return da_indirizzo or da_posizione, "stimato"
    return None, "mancante"


def completa_cap(leads: list[dict], zona: str, massimo: int = 40) -> int:
    """Cerca il CAP delle attività della zona che non lo hanno. Restituisce quante ne ha completate."""
    completate = 0
    da_fare = [l for l in leads
               if l.get("zona") == zona and (not l.get("cap") or l.get("cap_stimato") is True)
               and not l.get("cap_tentato_v2") and not l.get("opposizione")]
    for lead in da_fare[:massimo]:
        cap, affidabilita = stima_cap(lead)
        lead["cap_tentato_v2"] = True
        if cap:
            lead["cap"] = cap
            lead["cap_stimato"] = affidabilita  # confermato / incerto / stimato
            completate += 1
    return completate
