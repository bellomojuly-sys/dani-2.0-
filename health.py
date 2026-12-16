"""The "Salute" page (D2-142): one section per measure, in her order.

Giulia, 15 Dec: "Oggi" shows only today's values; each card opens this page,
where the charts and everything else about her health live. Her order:
sleep, energy, supplements, cycle, workouts, classes, steps; reading last (her
16 Dec: the reading card opens Salute like the others, D2-139).

A section whose data is not saved yet says so in ``placeholder`` and carries
no numbers: the page never invents a value. Each later row fills its own
section (sleep D2-134, energy D2-135, supplements D2-137, cycle history D2-147,
workouts D2-143, classes D2-144, steps D2-145).
"""

from cycle import estimate_phase

# key, title, what she reads while the data is not there yet
SECTIONS = [
    ("sonno", "Sonno", "Le ore dormite arriveranno dalla card Sonno della pagina Oggi."),
    ("energia", "Energia", "La tua energia arriverà dalla risposta della sera su Telegram."),
    ("integratori", "Integratori", "Gli integratori arriveranno dalla spunta della pagina Oggi."),
    ("ciclo", "Ciclo", "Imposta la data del ciclo in Impostazioni per vedere la fase."),
    ("allenamenti", "Allenamenti", "Il contatore dei 208 allenamenti dell'anno è in arrivo."),
    ("corsi", "Corsi", "Danza, step e zumba sono in arrivo."),
    ("passi", "Passi", "I passi di oggi sono in arrivo: prima a mano, poi da Fitbit."),
    # Her 16 Dec: every Oggi card opens Salute, the reading card too (D2-139).
    ("lettura", "Lettura", "Le pagine lette arriveranno dalla card Lettura della pagina Oggi."),
]


def _cycle_data(today, cycle_settings):
    """Today's phase with its dates as text, or None when no cycle is set."""
    if cycle_settings is None:
        return None
    phase = estimate_phase(today, cycle_settings)
    for field in ("next_start", "phase_start", "phase_end"):
        phase[field] = phase[field] and phase[field].isoformat()
    return phase


def health_sections(today, cycle_settings):
    """The page's sections in her order: [{"key", "title", "data", "placeholder"}].

    ``data`` is None and ``placeholder`` is the text to show when the section
    has nothing saved yet; otherwise ``placeholder`` is None."""
    data = {"ciclo": _cycle_data(today, cycle_settings)}
    sections = []
    for key, title, waiting in SECTIONS:
        value = data.get(key)
        sections.append({"key": key, "title": title, "data": value, "placeholder": None if value else waiting})
    return sections
