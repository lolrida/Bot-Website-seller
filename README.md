# Shop Finder: guida rapida

La macchina che trova attività senza sito web, prepara per ognuna un'anteprima del sito e una lettera, e conta le risposte.

```
TROVA (OpenStreetMap)  →  SCRIVI (anteprima + lettera con QR)  →  INVIA (per posta)  →  RISPOSTE (modulo nell'anteprima)
```

## Avvio

1. Apri PowerShell nella cartella `shop-finder`.
2. Avvia il pannello:
   ```powershell
   python server.py
   ```
3. Apri nel browser: http://127.0.0.1:8765
4. Premi **START**.

Il pannello funziona solo sul tuo computer. Per fermarlo: `Ctrl+C` nella finestra di PowerShell.

## Impostazioni (`config.json`)

| Campo | Cosa fa |
|---|---|
| `citta` | Il comune in cui cercare (nome esatto, es. "Bologna") |
| `max_attivita` | Quante nuove attività aggiungere a ogni START |
| `categorie` | Negozi, bar e ristoranti, artigiani: `true` o `false` |
| `escludi_catene` | Salta i negozi di catene (che hanno quasi sempre un sito) |
| `studio` | **I tuoi dati**: vanno nelle lettere e nell'informativa privacy. Obbligatori prima di spedire |
| `offerta` | Prezzo di realizzazione, canone mensile, giorni di consegna |
| `url_base_anteprime` | Indirizzo pubblico delle anteprime. Ora è locale: **va cambiato** quando le anteprime saranno online |

Dopo aver cambiato i dati dello studio o l'offerta, rigenera le lettere:
```powershell
python writer.py --rigenera
```

## Prima di spedire una lettera (obbligatorio)

Per ogni attività, nel pannello:
- [ ] **Verifica che non abbia davvero un sito** (link "cerca su Google"). OpenStreetMap non è completo: un'attività senza sito sulla mappa potrebbe averlo comunque.
- [ ] **Controlla il Registro Pubblico delle Opposizioni** per l'indirizzo postale.
- [ ] **CAP presente** nell'indirizzo (alcune schede di OpenStreetMap non lo hanno).

Il pannello non permette di segnare come "inviata" una lettera senza le prime due spunte.

## Prima di partire davvero (una volta sola)

- [ ] Partita IVA aperta e dati dello studio in `config.json`
- [ ] **Parere di un legale** su: pubblicità per posta con indirizzi presi da OpenStreetMap, testo dell'informativa breve nella lettera, informativa completa sul sito
- [ ] Anteprime pubblicate online (dominio + hosting) e `url_base_anteprime` aggiornato
- [ ] Modulo delle anteprime collegato a un server online (oggi le risposte arrivano solo al pannello locale)
- [ ] Servizio di spedizione delle lettere scelto (stampa in proprio o servizio postale online) e costo per lettera verificato

## Come gestisce la privacy

- Usa solo dati pubblici di OpenStreetMap (nome, indirizzo, orari, telefono se presente).
- Ogni lettera contiene un'informativa breve (art. 14 GDPR) e spiega come opporsi.
- Le anteprime non sono indicizzate dai motori di ricerca e dichiarano di **non essere il sito ufficiale** dell'attività.
- Chi preme "Non mi interessa" viene cancellato: della sua attività resta solo l'identificativo, per non ricontattarla mai più.
- Le risposte vengono registrate solo con il consenso privacy.

## File

| File | Contenuto |
|---|---|
| `finder.py` | Passo 1: cerca le attività su OpenStreetMap |
| `writer.py` | Passo 2: crea anteprime e lettere dai modelli |
| `server.py` | Pannello con START, contatori e registrazione delle risposte |
| `templates/` | Modelli dell'anteprima e della lettera (modificabili) |
| `data/attivita.json` | Elenco delle attività e del loro stato |
| `output/anteprime/`, `output/lettere/` | Pagine generate |

Dati delle attività: © OpenStreetMap contributors, licenza ODbL.
