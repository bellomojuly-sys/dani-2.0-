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
    "Chief, non serve la giornata perfetta. Serve la prossima ora fatta bene.",
    "July, il tuo futuro si costruisce con cose noiose fatte ogni giorno. Oggi è uno di quei giorni.",
    "Chief, la motivazione arriva dopo che hai iniziato, non prima. Apri il file.",
    "July, ieri è chiuso. Oggi conta solo quello che fai da adesso.",
    "Chief, una cosa alla volta. Le altre aspettano, promesso.",
    "July, non devi sentirti pronta. Devi solo cominciare.",
    "Chief, venticinque minuti di concentrazione valgono più di tre ore a metà.",
    "July, sei più brava di quanto ti racconti alle sette di mattina.",
    "Chief, finito batte perfetto. Sempre.",
    "July, la disciplina è un regalo che fai alla Giulia di stasera.",
    "Chief, il compito più pesante va fatto quando hai più energia. Cioè adesso.",
    "July, non confrontarti con nessuno. Confrontati con la te di un mese fa.",
    "Chief, se non sai da dove partire, parti dalla cosa più piccola.",
    "July, le giornate piene si reggono con l'acqua, il cibo e una pausa vera. Non saltarle.",
    "Chief, il calendario dice cosa fare. Tu decidi come farlo.",
    "July, un passo storto è comunque un passo avanti.",
    "Chief, oggi niente multitasking. Una finestra, un compito.",
    "July, la versione di te che vuoi diventare si alza e inizia. Anche stanca.",
    "Chief, non aspettare l'ispirazione: mettila in calendario.",
    "July, dire no a una cosa è dire sì alla tua priorità.",
    "Chief, la scadenza non si sposta guardandola. Si sposta lavorandoci.",
    "July, se oggi va storto, domani ricominci. Non c'è nessun conto da pagare.",
    "Chief, un'email alla volta, un blocco alla volta. Così si vince.",
    "July, sei arrivata fin qui da sola. Il resto lo fai anche meglio.",
    "Chief, scrivi la prima riga brutta. La seconda viene meglio.",
    "July, riposarsi fa parte del piano, non è un fallimento del piano.",
    "Chief, quando ti blocchi, chiediti: qual è il prossimo passo fisico?",
    "July, le persone forti non sono quelle che non cadono. Sono quelle che si rialzano presto.",
    "Chief, telefono lontano e un'ora piena. Poi te lo riprendi.",
    "July, la costanza batte il talento quando il talento non si presenta.",
    "Chief, oggi fai una cosa che la te di domani ringrazierà.",
    "July, non hai bisogno del permesso di nessuno per prenderti sul serio.",
    "Chief, se una cosa richiede meno di due minuti, falla subito.",
    "July, sei una che finisce le cose. Ricordatelo quando vuoi mollare.",
    "Chief, la paura di sbagliare costa più tempo dell'errore.",
    "July, bevi un bicchiere d'acqua e poi conquista il mondo. In quest'ordine.",
    "Chief, i progetti grandi si fanno a pezzi piccoli. Oggi ne tocca uno.",
    "July, la tua energia è preziosa: spendila su quello che conta.",
    "Chief, non controllare la posta prima di aver fatto la cosa importante.",
    "July, un giorno lento è comunque un giorno in cui ti sei mossa.",
    "Chief, quello che rimandi oggi domani pesa il doppio.",
    "July, hai già superato giornate peggiori di questa. Con stile.",
    "Chief, il piano è buono. Adesso tocca a te renderlo vero.",
    "July, sii gentile con te stessa, ma non farti sconti sulle cose importanti.",
    "Chief, una scrivania in ordine è mezza testa libera.",
    "July, il coraggio è fare la cosa anche con il batticuore.",
    "Chief, quando sei stanca, fai la versione minima. Ma falla.",
    "July, chi ti vede lavorare non vede la fatica. Tu sì, e vale.",
    "Chief, oggi conta più la direzione che la velocità.",
    "July, la Giulia che vuoi diventare non nasce domani. Nasce dalle scelte di oggi.",
    "Chief, i dettagli fanno la differenza, ma prima finisci la bozza.",
    "July, sorridi: hai un piano, un'assistente e una giornata intera.",
    "Chief, se non lo misuri, non lo migliori. Segna quanto ci hai messo.",
    "July, il tuo valore non dipende da quanto fai oggi.",
    "Chief, comincia dalla parte che ti fa più paura. Poi è tutta discesa.",
    "July, le abitudini piccole costruiscono vite grandi.",
    "Chief, oggi sii la persona più concentrata della stanza.",
    "July, prenditi cinque minuti di aria fuori. Il cervello ringrazia.",
    "Chief, una consegna fatta presto è una serata libera.",
    "July, non tutto deve essere difficile per avere valore.",
    "Chief, le idee si parcheggiano, i task si fanno. Non confondere le due cose.",
    "July, ti meriti la vita che stai costruendo. Continua a costruirla.",
    "Chief, finisci quello che hai iniziato prima di aprire altro.",
    "July, lo stress dice che ci tieni. Ora trasformalo in azione.",
    "Chief, la concentrazione è un muscolo. Oggi lo alleni.",
    "July, sei in anticipo sulla vita che temevi di avere.",
    "Chief, una buona giornata comincia dal primo blocco rispettato.",
    "July, ricordati di mangiare come una persona adulta. Poi spacca.",
    "Chief, la professionalità è fare bene anche quando nessuno controlla.",
    "July, ogni volta che mantieni una promessa a te stessa, ti fidi un po' di più.",
    "Chief, non cercare il tempo libero: crealo finendo prima.",
    "July, la calma è una scelta. Scegliila prima di aprire Slack.",
    "Chief, oggi meno riunioni nella testa e più lavoro sullo schermo.",
    "July, sei la protagonista, non la spettatrice della tua settimana.",
    "Chief, quando una cosa è chiara, falla. Quando non è chiara, chiedi.",
    "July, la stanchezza passa, il lavoro fatto resta.",
    "Chief, una pagina al giorno fa un libro all'anno.",
    "July, non devi fare tutto. Devi fare le cose giuste.",
    "Chief, i risultati arrivano in ritardo rispetto all'impegno. Continua lo stesso.",
    "July, oggi trattati come tratteresti la tua migliore amica.",
    "Chief, chiudi le schede che non servono. Anche quelle in testa.",
    "July, il momento giusto è quasi sempre adesso.",
    "Chief, se il compito è enorme, il primo passo è aprire il documento.",
    "July, sei fatta per le cose difficili. Lo hai già dimostrato.",
    "Chief, il lavoro profondo si fa al mattino. La posta può aspettare.",
    "July, la tua storia la scrivi tu, una giornata per volta.",
    "Chief, l'errore di oggi è la competenza di domani.",
    "July, prenditi il merito delle cose che hai fatto ieri.",
    "Chief, niente scuse brillanti oggi. Solo lavoro onesto.",
    "July, un respiro profondo e via: la giornata è tua.",
    "Chief, quando finisci un blocco, alzati e muoviti. Poi il prossimo.",
    "July, essere ambiziosa e stare bene non sono in conflitto.",
    "Chief, la chiarezza viene facendo, non pensando.",
    "July, sei già la donna che gestisce tutto questo. Non è poco.",
    "Chief, oggi meno perfezione, più consegne.",
    "July, la gentilezza verso te stessa ti rende più veloce, non più lenta.",
    "Chief, un obiettivo senza un blocco in calendario è solo un desiderio.",
    "July, ogni giorno è una nuova occasione di fare una cosa sola, bene.",
    "Chief, alla fine della giornata conta cosa hai chiuso, non cosa hai aperto.",
    "July, guardati indietro un momento: guarda quanta strada. Ora avanti.",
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
