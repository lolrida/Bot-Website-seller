# Mettere Shop Finder online (Render)

Così il pannello si apre da qualsiasi telefono o computer, anche con il tuo PC spento, e le anteprime dei QR diventano raggiungibili dai negozianti.

**Costo indicativo:** circa 7,25 $ al mese (piano Starter 7 $ + disco da 1 GB 0,25 $). Verifica il prezzo attuale su render.com/pricing prima di confermare. Il piano gratuito non va bene: si spegne dopo 15 minuti di inattività e non conserva i dati.

## Cosa è pubblico e cosa no

| Indirizzo | Chi lo vede |
|---|---|
| `/` (pannello), `/lettere/...`, comandi | **Solo tu**, con utente `admin` e la tua password |
| `/p/...` (anteprime) | Chiunque abbia il link (i negozianti, tramite QR). Non compaiono su Google |
| Modulo dell'anteprima | Chiunque, con limite anti-spam |

## Passi (li fai tu: account e pagamento sono tuoi)

1. Vai su **render.com** e registrati con **"Sign in with GitHub"** (usa l'account `lolrida`).
2. Clicca **New → Blueprint** e scegli il repository **Bot-Website-seller**. Render legge da solo il file `render.yaml`.
3. Ti chiederà due valori:
   - **SF_PASSWORD**: inventa una password lunga (almeno 16 caratteri). È quella del pannello. Non mandarla a nessuno, nemmeno a Claude.
   - **SF_URL_PUBBLICO**: per ora scrivi `https://shop-finder.onrender.com`. Se Render assegna un indirizzo diverso, lo correggi dopo (passo 6).
4. Render ti mostra il costo: **controllalo e conferma solo se ti va bene**. Ti chiederà una carta di pagamento.
5. Aspetta qualche minuto che il servizio sia "Live".
6. Copia l'indirizzo che Render mostra in alto (es. `https://shop-finder-abcd.onrender.com`). Se è diverso da quello del passo 3: **Environment → SF_URL_PUBBLICO** → incolla l'indirizzo giusto → **Save** (il servizio riparte da solo).
7. Apri l'indirizzo dal telefono: il browser chiede utente (`admin`) e password. Premi **START**.

## I dati del tuo studio (per le lettere)

Il repository GitHub è pubblico: **non scrivere i tuoi dati in `config.json`**. Inseriscili su Render, che li tiene privati:
**Environment → Add Environment Variable**, una riga per ciascuno, poi **Save Changes**.

| Variabile | Esempio |
|---|---|
| `SF_STUDIO_NOME` | Mario Rossi Web |
| `SF_STUDIO_EMAIL` | la tua email |
| `SF_STUDIO_INDIRIZZO` | Via Roma 1, 40100 Bologna |
| `SF_STUDIO_PIVA` | la partita IVA (quando l'avrai aperta) |
| `SF_STUDIO_TELEFONO` | facoltativo |
| `SF_STUDIO_PRIVACY_URL` | link alla tua informativa privacy completa |

Al riavvio il servizio rigenera da solo anteprime e lettere con i dati nuovi. Il riquadro giallo nel pannello elenca quelli che mancano ancora.

## Da sapere
- Le attività trovate sul tuo PC **non** vengono copiate online: online si parte da zero premendo START.
- Ogni volta che aggiorno il codice su GitHub, Render lo rimette online da solo.
- Prima di spedire le lettere vale tutto quello che c'è nel README (dati dello studio, parere legale, verifiche per ogni attività).
