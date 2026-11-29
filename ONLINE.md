# Mettere Shop Finder online (Render)

Così il pannello si apre da qualsiasi telefono o computer, anche con il tuo PC spento, e le anteprime dei QR diventano raggiungibili dai negozianti.

**Costo indicativo:** circa 7,25 $ al mese (piano Starter 7 $ + disco da 1 GB 0,25 $). Verifica il prezzo attuale su render.com/pricing prima di confermare. Il piano gratuito non va bene: si spegne dopo 15 minuti di inattività e non conserva i dati.

## Cosa è pubblico e cosa no

| Indirizzo | Chi lo vede |
|---|---|
| `/` (pannello), `/lettere/...`, comandi | **Solo tu**, con utente `admin` e la tua password |
| `/p/...` (anteprime) | Chiunque abbia il link (i negozianti, tramite QR). Non compaiono su Google |
| Modulo dell'anteprima | Chiunque, con limite anti-spam |
| `/cerca` (pagina "Cerca la tua attività") | Chiunque: è la pagina da pubblicizzare. Vedi ANNUNCI.md |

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

## Il tuo dominio (es. sumisuraweb.live)

Sul tuo dominio la home è il **sito dello studio** (la pagina "Cerca la tua attività"), con la privacy su `/privacy`. Il pannello resta privato: lo apri da `tuodominio/pannello` oppure dal solito indirizzo di Render, sempre con utente e password.

1. Su Render apri il servizio **shop-finder** → **Settings** → **Custom Domains** → **Add Custom Domain**.
2. Aggiungi `sumisuraweb.live`, poi di nuovo **Add** con `www.sumisuraweb.live`.
3. Render ti mostra i record DNS da creare (di solito un record **A** per il dominio senza www e un **CNAME** per www). Copiali **esattamente come li mostra Render**.
4. Vai sul sito dove hai comprato il dominio → gestione **DNS** del dominio → crea quei record. Se ci sono già record A o CNAME vecchi con lo stesso nome (es. una pagina "parcheggiata"), cancellali.
5. Torna su Render e premi **Verify**. Può servire da qualche minuto a qualche ora. Il lucchetto (https) arriva da solo e gratis.
6. Quando `https://sumisuraweb.live` si apre: **Environment → SF_URL_PUBBLICO** = `https://sumisuraweb.live` → **Save Changes**. Da quel momento anteprime, QR delle lettere e modulo usano il tuo dominio. I vecchi link `onrender.com/p/...` continuano a funzionare.

Se non imposti `SF_STUDIO_PRIVACY_URL`, il link all'informativa nelle lettere e nelle anteprime è la pagina `/privacy` del sito. Fai controllare quel testo da un consulente privacy.

## I dati del tuo studio (per le lettere)

Il repository GitHub è pubblico: **non scrivere i tuoi dati in `config.json`**. Inseriscili su Render, che li tiene privati:
**Environment → Add Environment Variable**, una riga per ciascuno, poi **Save Changes**.

| Variabile | Esempio |
|---|---|
| `SF_STUDIO_NOME` | Mario Rossi Web |
| `SF_STUDIO_EMAIL` | la tua email |
| `SF_STUDIO_PRIVACY_URL` | link alla tua informativa privacy completa |

Partita IVA e indirizzo dello studio **non compaiono** né nelle lettere né nelle anteprime: non serve inserirli.

Al riavvio il servizio rigenera da solo anteprime e lettere con i dati nuovi. Il riquadro giallo nel pannello elenca quelli che mancano ancora.

## Email automatica a chi compila il modulo (Gmail)

Quando un titolare compila il modulo dell'anteprima, il sistema gli manda **dalla tua Gmail** un'email di conferma con i prossimi passi, e manda **a te** un avviso con i suoi contatti. Solo a chi compila il modulo: mai a negozi che non l'hanno chiesto. Una sola email per attività.

1. Attiva la **verifica in due passaggi** sul tuo account Google (myaccount.google.com → Sicurezza).
2. Sempre in Sicurezza, cerca **"Password per le app"**, crea una password chiamata "Shop Finder" e copia le 16 lettere.
3. Su Render, **Environment**, aggiungi:
   - `SF_GMAIL_UTENTE` = il tuo indirizzo Gmail
   - `SF_GMAIL_APP_PASSWORD` = le 16 lettere (senza spazi)
4. **Save Changes**. Nel pannello sparisce l'etichetta gialla "Email automatica non attiva".

La password per le app non è la password del tuo account: puoi revocarla quando vuoi dalla stessa pagina di Google. Non scriverla in chat né nel codice.

## Da sapere
- Le attività trovate sul tuo PC **non** vengono copiate online: online si parte da zero premendo START.
- Ogni volta che aggiorno il codice su GitHub, Render lo rimette online da solo.
- Prima di spedire le lettere vale tutto quello che c'è nel README (dati dello studio, parere legale, verifiche per ogni attività).
