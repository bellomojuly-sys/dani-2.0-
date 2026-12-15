"""A short motivational sentence at the end of the morning message (D2-132).

Giulia, 15 Dec: "ogni giorno deve essere una pillola motivazionale che mi
arriva insieme al messaggio del buongiorno". Her choice A (Decision Log
`docs/DECISION-LOG-D2-132-motivation.md`): a fixed list of 100 sentences in
Dani's voice, written once and reviewed by her, no model. The sentence of a
day is chosen from the date, so:

  - the same day always gives the same sentence (a resent briefing does not
    change it);
  - two consecutive days never give the same sentence;
  - a sentence comes back only after 100 days.

"Chief" is for work, "July" for personal things (D2-062).
"""

from datetime import date

MAX_CHARS = 140  # one or two lines on the phone, never a paragraph

SENTENCES = [
    "Chief, nessuno verrà a salvarti. Per fortuna non ti serve: alzati e lavora.",
    "July, le scuse non finiscono i progetti. Tu sì.",
    "Chief, la motivazione è per i dilettanti. Tu hai un calendario.",
    "July, ieri hai rimandato. Oggi niente replica.",
    "Chief, il divano non ti ha mai pagato l'affitto.",
    "July, \"lo faccio dopo\" è la bugia preferita della te pigra. Non ascoltarla.",
    "Chief, se stai leggendo questo, sei sveglia. Quindi non hai più alibi.",
    "July, la te del futuro ti sta guardando. Non farle fare brutte figure.",
    "Chief, finito batte perfetto. Perfetto e non consegnato vale zero.",
    "July, stanca va bene. Ferma no.",
    "Chief, il compito che eviti è esattamente quello che devi fare per primo.",
    "July, nessuno si ricorderà della tua scusa. Tutti si ricorderanno del risultato.",
    "Chief, scrolla meno, costruisci di più. Il feed non ti assume.",
    "July, il mondo non ti deve niente. Vai a prenderti quello che vuoi.",
    "Chief, hai 24 ore come tutte. La differenza la fai tu, non l'agenda.",
    "July, piangersi addosso brucia calorie zero. Muoviti.",
    "Chief, telefono in un'altra stanza. Sì, adesso. Sì, sul serio.",
    "July, la comfort zone è comoda anche per restare mediocri. Esci.",
    "Chief, non hai bisogno di più tempo. Hai bisogno di meno distrazioni.",
    "July, se fosse facile lo farebbero tutte. Per questo lo fai tu.",
    "Chief, la scadenza non ha pietà. Tu nemmeno, con la procrastinazione.",
    "July, la te che vuoi diventare non sta aspettando che tu sia pronta.",
    "Chief, meno riunioni nella testa, più righe scritte sullo schermo.",
    "July, \"non ho voglia\" non è un'informazione utile. Inizia.",
    "Chief, chi si lamenta perde tempo due volte: prima e dopo.",
    "July, la disciplina fa male oggi. Il rimpianto fa male per anni.",
    "Chief, il talento senza lavoro è solo un potenziale sprecato. Lavora.",
    "July, hai dormito? Bene. Non hai dormito? Fai la versione minima. Ma falla.",
    "Chief, l'ispirazione arriva mentre lavori. Mai sul divano.",
    "July, nessuno ti applaude per le cose che stavi per fare.",
    "Chief, non controllare la posta. Lo sai perché lo vuoi fare: per scappare.",
    "July, la paura è solo un segnale che stai andando nella direzione giusta. Avanti.",
    "Chief, un'ora piena vale più di una giornata a metà. Smettila di fare finta.",
    "July, ogni promessa a te stessa che rompi ti costa fiducia. Oggi la mantieni.",
    "Chief, il lavoro difficile non diventa facile se lo guardi. Diventa più grande.",
    "July, tu non sei stanca, sei annoiata. Cambia blocco, non mollare.",
    "Chief, gli altri dormono, tu costruisci. Poi non chiederti perché vinci.",
    "July, smettila di cercare il momento giusto. Il momento giusto è passato ieri.",
    "Chief, il piano c'è. L'unica cosa che manca sei tu al lavoro.",
    "July, una giornata buttata non torna indietro. Non regalarne neanche mezza.",
    "Chief, la bozza brutta di oggi batte l'idea geniale che resta in testa.",
    "July, sei troppo brava per accontentarti di \"abbastanza\".",
    "Chief, il curriculum non si aggiorna da solo e i progetti non si chiudono da soli.",
    "July, il tuo cervello ti offrirà mille scuse. Rifiutale tutte, con educazione.",
    "Chief, quello che rimandi oggi domani ti presenta il conto con gli interessi.",
    "July, le donne che ammiri hanno avuto giornate come questa. Hanno lavorato lo stesso.",
    "Chief, se ti stai organizzando da più di dieci minuti, stai procrastinando.",
    "July, ricominciare da capo non è un piano. Finire sì.",
    "Chief, la concentrazione si allena. Oggi niente esenzioni.",
    "July, il tempo che sprechi a decidere da dove iniziare è già lavoro perso.",
    "Chief, nessuna interruzione per le prossime due ore. Chi ha bisogno di te aspetta.",
    "July, essere occupata non vuol dire essere produttiva. Fai la cosa importante.",
    "Chief, i risultati non ti chiedono come ti senti. Chiedono se l'hai fatto.",
    "July, a fine giornata o hai i risultati o hai le scuse. Scegli adesso.",
    "Chief, smetti di aprire schede nuove. Chiudi quella che hai davanti.",
    "July, se aspetti di sentirti motivata, aspetterai fino a marzo.",
    "Chief, la tua concorrenza non si è presa la mattinata libera.",
    "July, nessuno costruirà la tua vita al posto tuo. Nemmeno io: io ti ricordo e basta.",
    "Chief, una consegna in ritardo è una promessa rotta. Oggi niente promesse rotte.",
    "July, puoi essere stanca e brillante nello stesso giorno. Dimostralo.",
    "Chief, le cose noiose fatte bene sono quelle che ti fanno assumere.",
    "July, la versione pigra di te ha già avuto abbastanza giorni. Oggi tocca all'altra.",
    "Chief, prima il lavoro profondo, poi le chiacchiere. Non il contrario.",
    "July, non hai fallito finché non ti fermi. Quindi non fermarti.",
    "Chief, il perfezionismo è solo procrastinazione con un vestito elegante.",
    "July, il successo è noioso: le stesse cose giuste, ogni giorno. Benvenuta.",
    "Chief, i progetti grandi muoiono di piccoli rimandi. Oggi niente rimandi.",
    "July, mangia, bevi acqua, e poi fai paura a qualcuno con quanto sei efficiente.",
    "Chief, non sei in pausa. Sei in fuga. Torna al blocco.",
    "July, sei capace di molto più di quello che fai quando nessuno ti guarda. Fallo lo stesso.",
    "Chief, ogni minuto su Instagram è un minuto regalato a qualcun altro.",
    "July, non aspettare il lunedì. Il lunedì è una scusa con il calendario.",
    "Chief, smettila di dire \"ci provo\". Dì \"lo faccio\", e poi fallo.",
    "July, la vita che vuoi non arriva per posta. Si costruisce con i blocchi in calendario.",
    "Chief, dieci minuti di lavoro vero adesso valgono più di un'ora di sensi di colpa stasera.",
    "July, quel task ti fa paura? Bene. Adesso ha meno potere: lo apri.",
    "Chief, il lavoro non si fa da solo mentre tu \"ti prepari mentalmente\".",
    "July, l'unica che può sabotarti oggi sei tu. Non darle la soddisfazione.",
    "Chief, ambizione senza agenda è solo un sogno a occhi aperti.",
    "July, sei qui per vincere, non per partecipare.",
    "Chief, il \"quasi finito\" non esiste. O è finito, o non lo è.",
    "July, ti lamenti della scadenza? La scadenza è la stessa di ieri. Lavora.",
    "Chief, questa mattina decide la giornata. Non sprecarla a guardare il soffitto.",
    "July, nessuno ricorda chi si è arresa al secondo ostacolo.",
    "Chief, la mediocrità è comodissima. Per questo è piena di gente. Tu no.",
    "July, sorridi pure, ma prima chiudi il primo blocco.",
    "Chief, le idee valgono poco. L'esecuzione vale tutto. Esegui.",
    "July, lavora in silenzio e lascia che siano i risultati a fare rumore.",
    "Chief, se oggi non fai niente, domani sarai esattamente dove sei adesso. Ti va bene?",
    "July, coraggio non vuol dire non avere paura. Vuol dire aprire il file lo stesso.",
    "Chief, sei la capa di te stessa. Non farti licenziare.",
    "July, il riposo te lo guadagni. Prima il lavoro, poi la serata libera.",
    "Chief, nessun piano sopravvive a una mattina persa sul telefono. Posalo.",
    "July, i sogni senza scadenza sono solo desideri. Hai le scadenze: usale.",
    "Chief, smettila di essere gentile con la procrastinazione. Non se lo merita.",
    "July, oggi o ti alleni o trovi una scusa. Le scuse non fanno muscoli.",
    "Chief, la tua lista non diventa più corta se la rileggi. Diventa più corta se la fai.",
    "July, chi vuole trova un modo. Chi non vuole trova una scusa. Tu trovi il modo.",
    "Chief, a fine giornata conta cosa hai chiuso. Il resto è rumore.",
    "July, guarda quanta strada hai fatto. Adesso smettila di guardare e cammina.",
]


def check(sentences):
    """Raise ValueError when the list cannot be used as one sentence per day."""
    if not sentences:
        raise ValueError("the list of sentences is empty")
    for sentence in sentences:
        if not sentence.strip():
            raise ValueError("a sentence is empty")
        if "\n" in sentence:
            raise ValueError(f"a sentence has more than one line: {sentence!r}")
        if len(sentence) > MAX_CHARS:
            raise ValueError(f"a sentence is longer than {MAX_CHARS} characters: {sentence!r}")
    if len(set(sentences)) != len(sentences):
        raise ValueError("two sentences are the same")


check(SENTENCES)  # a broken edit of the list stops the app at start, not on a morning


def sentence_for(day: date) -> str:
    """Return the sentence of ``day``: the same for the same day, different the next day."""
    return SENTENCES[day.toordinal() % len(SENTENCES)]
