# dani-backup

Backup settimanale dei dati di Dani da Supabase. Repository **privato**.

## Cosa fa

Ogni domenica alle 22:47 (ora di Amsterdam, d'inverno) GitHub legge Supabase e salva qui:

| Dove | Cosa |
|---|---|
| `pagine/chi-sono-e-come-pianifico.md` | la tua pagina "Chi sono e come pianifico" |
| `pagine/chi-e-dani.md` | la pagina "Chi è Dani" |
| `data/kv.json` | impostazioni, ciclo, diario (`mood:`), focus (`focus:`), token (`usage:`), integratori, libri del giorno… |
| `data/measures.json` | sonno, energia, pagine lette, integratori, giorno per giorno |
| `data/conversations.json` | le conversazioni con Dani (app e Telegram) |
| `data/events.json` | cosa ha fatto Dani da sola e come hai reagito |

Ogni settimana è un commit: nella cronologia trovi la versione di ogni domenica.
Token, password e chiavi segrete **non** vengono mai copiati.

Non manda messaggi. Se un backup fallisce (Supabase non risponde, o darebbe una
tabella vuota al posto di una piena), GitHub ti manda **una mail**.

## Impostazione (una volta sola)

Settings → Secrets and variables → Actions → **New repository secret**, due volte:

- `SUPABASE_URL` — lo stesso valore che c'è su Render
- `SUPABASE_SERVICE_KEY` — lo stesso valore che c'è su Render

Poi Actions → "Backup settimanale di Dani" → **Run workflow**, per il primo backup subito.

## Rimettere qualcosa su Supabase

Da un computer, in una copia di questo repository alla versione che vuoi:

```
SUPABASE_URL=... SUPABASE_SERVICE_KEY=... python3 restore.py page:life
```

Mostra cosa riscriverebbe e chiede "sì" prima di scrivere. `--all` rimette tutta la tabella kv.

## Test

```
python3 -m pytest -q
```
