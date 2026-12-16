# Da fare (D2-152) — il backup settimanale non è ancora attivo

Questa cartella è il contenuto del repository privato `dani-backup`, pronto e testato
(16 dicembre). Qui dentro NON gira: GitHub esegue i workflow solo nella cartella
`.github/` alla radice di un repository.

1. Su github.com/new crea `dani-backup`, **Private**, vuoto (niente README).
2. In https://github.com/apps/claude/installations/select_target aggiungi `dani-backup`
   ai repository dell'app Claude (16 dic: dopo averlo creato, la sessione non lo vedeva ancora).
3. Chiedi a Claude: "pubblica la cartella backup/ in dani-backup".
4. In `dani-backup` → Settings → Secrets and variables → Actions: `SUPABASE_URL` e
   `SUPABASE_SERVICE_KEY` (gli stessi valori di Render).
5. Actions → "Backup settimanale di Dani" → **Run workflow**: il primo backup.
