"""Nomi italiani e testi di esempio per le categorie di OpenStreetMap."""

# (chiave OSM, valore OSM) -> (nome italiano, frase per l'anteprima, colore)
CATEGORIE = {
    ("shop", "bakery"): ("Panetteria", "Pane, focacce e dolci sfornati ogni giorno.", "#b5651d"),
    ("shop", "pastry"): ("Pasticceria", "Dolci artigianali per ogni occasione.", "#c0587e"),
    ("shop", "butcher"): ("Macelleria", "Carni selezionate e consigli su misura.", "#9b2c2c"),
    ("shop", "greengrocer"): ("Frutta e verdura", "Prodotti freschi e di stagione.", "#3f7d3a"),
    ("shop", "convenience"): ("Alimentari", "La spesa di tutti i giorni, sotto casa.", "#2f6f73"),
    ("shop", "deli"): ("Gastronomia", "Specialità e piatti pronti preparati con cura.", "#8a5a2b"),
    ("shop", "wine"): ("Enoteca", "Vini scelti con passione, da scoprire insieme.", "#6d1f3c"),
    ("shop", "hairdresser"): ("Parrucchiere", "Tagli, colore e cura dei capelli.", "#7b4fa0"),
    ("shop", "beauty"): ("Centro estetico", "Trattamenti di bellezza e benessere.", "#b4568a"),
    ("shop", "clothes"): ("Abbigliamento", "Capi selezionati per ogni stile.", "#34495e"),
    ("shop", "shoes"): ("Calzature", "Scarpe comode e di qualità.", "#5a4634"),
    ("shop", "florist"): ("Fiorista", "Fiori freschi e composizioni per ogni momento.", "#c0392b"),
    ("shop", "optician"): ("Ottica", "Occhiali, lenti e controllo della vista.", "#1f5f8b"),
    ("shop", "jewelry"): ("Gioielleria", "Gioielli e orologi da regalare e regalarsi.", "#9c7a1d"),
    ("shop", "hardware"): ("Ferramenta", "Tutto per casa, lavori e fai da te.", "#5d6d7e"),
    ("shop", "books"): ("Libreria", "Libri, consigli di lettura e incontri.", "#6b4f2a"),
    ("shop", "pet"): ("Negozio per animali", "Cibo e accessori per i tuoi animali.", "#2e7d5b"),
    ("shop", "bicycle"): ("Biciclette", "Vendita e riparazione di biciclette.", "#1e8449"),
    ("shop", "car_repair"): ("Officina", "Riparazioni e manutenzione dell'auto.", "#2c3e50"),
    ("shop", "tailor"): ("Sartoria", "Riparazioni e capi su misura.", "#6c3483"),
    ("shop", "laundry"): ("Lavanderia", "Pulito e stirato, senza pensieri.", "#2471a3"),
    ("shop", "dry_cleaning"): ("Lavanderia", "Pulito e stirato, senza pensieri.", "#2471a3"),
    ("shop", "gift"): ("Articoli da regalo", "Idee regalo per ogni occasione.", "#a04000"),
    ("shop", "furniture"): ("Arredamento", "Mobili e soluzioni per la casa.", "#784212"),
    ("shop", "tobacco"): ("Tabaccheria", "Tabacchi, valori bollati e servizi.", "#566573"),
    ("amenity", "cafe"): ("Bar e caffetteria", "Colazioni, caffè e una pausa piacevole.", "#7e5109"),
    ("amenity", "bar"): ("Bar", "Aperitivi e buona compagnia.", "#7e5109"),
    ("amenity", "pub"): ("Pub", "Birre, musica e serate in compagnia.", "#6e2c00"),
    ("amenity", "restaurant"): ("Ristorante", "Cucina genuina e piatti della tradizione.", "#a93226"),
    ("amenity", "fast_food"): ("Cibo da asporto", "Buono, veloce e da portare via.", "#ca6f1e"),
    ("amenity", "ice_cream"): ("Gelateria", "Gelato artigianale preparato ogni giorno.", "#d35400"),
    ("craft", "shoemaker"): ("Calzolaio", "Riparazione e cura delle scarpe.", "#5a4634"),
    ("craft", "tailor"): ("Sartoria", "Riparazioni e capi su misura.", "#6c3483"),
    ("craft", "carpenter"): ("Falegnameria", "Lavori in legno su misura.", "#7d5a3a"),
    ("craft", "electrician"): ("Elettricista", "Impianti elettrici e riparazioni.", "#b7950b"),
    ("craft", "plumber"): ("Idraulico", "Impianti, riparazioni e interventi rapidi.", "#2471a3"),
}

DEFAULT = ("Attività locale", "Al servizio del quartiere, con cura e passione.", "#1f5f4a")


def categoria(tags: dict) -> tuple[str, str, str]:
    """Restituisce (nome italiano, frase, colore) per i tag di un elemento OSM."""
    for key in ("shop", "amenity", "craft"):
        value = tags.get(key)
        if value and (key, value) in CATEGORIE:
            return CATEGORIE[(key, value)]
    if tags.get("amenity") == "restaurant" and "pizza" in tags.get("cuisine", ""):
        return ("Pizzeria", "Pizza cotta al momento, da gustare o da asporto.", "#a93226")
    if "shop" in tags:
        return ("Negozio", DEFAULT[1], DEFAULT[2])
    if "craft" in tags:
        return ("Artigiano", "Lavori artigianali fatti a regola d'arte.", DEFAULT[2])
    return DEFAULT
