"""User interface in English or German. Texts are written in English in the code and pass through t().

t("Text {n}", n=3) translates and fills in values. English is the default; without a German translation
the English text stays. tests/test_units.py checks that every t("...") text has an entry in DE.
"""

LANG = "en"
LANGS = {"en": "English", "de": "Deutsch"}


def set_lang(lang):
    global LANG
    LANG = lang if lang in LANGS else "en"


def t(text, **kw):
    s = DE.get(text, text) if LANG == "de" else text
    return s.format(**kw) if kw else s


DE = {
    "Loading prices ...": "Preise werden geladen ...",
    "✓ {n} rows copied, paste them into Excel for example": "✓ {n} Zeilen kopiert, z. B. in Excel einfügen",
    "Clipboard is busy, please try again": "Zwischenablage ist gerade belegt, bitte noch einmal versuchen",
    "no price": "kein Preis",
    "{n} prices loaded ({league})": "{n} Preise geladen ({league})",
    "No prices for {league}: {e}": "Keine Preise für {league}: {e}",
    "Hide values": "Werte ausblenden",
    "Hide window": "Fenster ausblenden",
    "Show window": "Fenster anzeigen",
    "Settings": "Einstellungen",
    "Reset window and buttons": "Fenster und Buttons zurücksetzen",
    "Quit": "Beenden",
    "No open stash found": "Kein offener Stash gefunden",
    "{title}: no items with a market price found": "{title}: keine Items mit festem Marktpreis gefunden",
    "Scan failed, see log.txt in the data folder": "Fehler beim Scan, siehe log.txt im Datenordner",
    "the league": "die Liga",
    "since {d}": "seit {d}",
    "just now": "gerade eben",
    "since yesterday": "seit gestern",
    "{m} min ago": "vor {m} min",
    "{h} h ago": "vor {h} Std",
    "{d} days ago": "vor {d} Tagen",
    "7 days {p}": "7 Tage {p}",
    "uncertain match": "Erkennung unsicher",
    "not in the total": "nicht in der Summe",
    "{n} kinds": "{n} Sorten",
    "Tab value, 7 days": "Wert des Tabs, 7 Tage",
    "{n} tabs": "{n} Tabs",
    "1 tab": "1 Tab",
    "+{n} more": "+{n} weitere",
    "{n} with low trade not counted": "{n} mit wenig Handel nicht gezählt",
    "~ low trade  ·  ? uncertain": "~ wenig Handel  ·  ? unsicher",
    "heavily traded": "reger Handel",
    "moderately traded": "mäßiger Handel",
    "low trade, price fluctuates": "wenig Handel, Preis schwankt",
    "Sell tip": "Verkaufstipp",
    "STASH TOTAL": "STASH GESAMT",
    "ITEM": "ITEM",
    "VALUE": "WERT",
    "7 DAYS": "7 TAGE",
    "EACH": "STÜCK",
    "COUNT": "ANZAHL",
    "new tab added": "Tab neu gemerkt",
    "1 div = {r} ex": "1 div = {r} ex",
    "{n} without price": "{n} ohne Preis",
    "Setup": "Einrichtung",
    "Save": "Speichern",
    "Cancel": "Abbrechen",
    "Customize": "Anpassen",
    "Use defaults": "Standard übernehmen",
    "Back": "Zurück",
    "Done": "Fertig",
    "Next": "Weiter",
    "Step {n} of {m}": "Schritt {n} von {m}",
    "General": "Allgemein",
    "Hotkeys": "Tasten",
    "Colors": "Farben",
    "Design": "Design",
    "Stash": "Stash",
    "About": "Über",
    "Shows what your items are worth, right in your stash.":
        "Zeigt dir direkt im Stash, was deine Items wert sind.",
    "1.  Open your stash and press the key": "1.  Stash öffnen und Taste drücken",
    "{key} reads the open tab. After switching tabs, just press {key} again. Esc hides the values.":
        "Mit {key} liest du den offenen Tab. Nach einem Tab-Wechsel einfach noch einmal {key} drücken. Esc blendet die Werte aus.",
    "2.  Read the values": "2.  Werte ablesen",
    "Every recognized item gets a price tag. A window next to it lists everything by value, plus the total of all tabs you have read.":
        "Jedes erkannte Item bekommt ein Preisschild. Daneben listet ein Fenster alles nach Wert auf, dazu den Wert aller gelesenen Tabs zusammen.",
    "3.  Move things where you like": "3.  Verschieben, wie du willst",
    "Drag the window by its header and the buttons with the mouse. The position is remembered.":
        "Fenster an der Kopfzeile ziehen, Buttons einfach mit der Maus. Der Platz wird gemerkt.",
    "The game must run windowed or borderless. The program reads the screen only once per key press to recognize the items and never clicks anything in the game. Prices come from poe.ninja and are estimates. This product isn't affiliated with or endorsed by Grinding Gear Games in any way.":
        "Das Spiel muss im Fenstermodus oder randlos laufen. Das Programm liest den Bildschirm nur einmal je Tastendruck, um die Items zu erkennen, und klickt nichts im Spiel. Die Preise kommen von poe.ninja und sind Richtwerte. Dieses Produkt steht in keiner Verbindung zu Grinding Gear Games und wird nicht von GGG unterstützt oder empfohlen.",
    "League": "Liga",
    "Automatic (current league)": "Automatisch (aktuelle Liga)",
    "Show prices": "Preise anzeigen",
    "Automatic (Divine from 1 Divine)": "Automatisch (ab 1 Divine in Divine)",
    "Always in Exalted": "Immer in Exalted",
    "Always in Divine": "Immer in Divine",
    "Language": "Sprache",
    "Display": "Anzeige",
    "Show buttons while values are shown": "Buttons anzeigen, solange Werte eingeblendet sind",
    "Show value window": "Wertefenster anzeigen",
    "Also label low-value items in the stash": "Auch Kleinkram im Stash beschriften",
    "Show stash total in the value window": "Stash-Gesamtwert im Wertefenster zeigen",
    "Position": "Position",
    "Drag the value window by its header, the buttons directly with the mouse.":
        "Wertefenster an der Kopfzeile ziehen, Buttons direkt mit der Maus.",
    "Reset": "Zurücksetzen",
    "Position will be reset when you save.": "Position wird beim Speichern zurückgesetzt.",
    "Save scans for troubleshooting": "Scans zur Fehlersuche speichern",
    "Keeps the last stash image of each tab type, only on this PC.":
        "Behält von jeder Tab-Art das letzte Bild vom Stash, nur auf diesem PC.",
    "Open data folder": "Datenordner öffnen",
    "Click a field and press the key you want, also with Ctrl, Alt or Shift. Remove with the ✕.":
        "Auf ein Feld klicken und die gewünschte Taste drücken, auch mit Strg, Alt oder Umschalt. Entfernen mit dem ✕.",
    "Read stash": "Stash lesen",
    "Reads the open tab, again after switching tabs.":
        "Liest den offenen Tab, auch nach einem Tab-Wechsel neu.",
    "Hides price tags and window.": "Blendet Schilder und Fenster aus.",
    "Toggle the value window only": "Nur das Wertefenster umschalten",
    "The price tags in the stash stay.": "Die Preisschilder im Stash bleiben.",
    "Open settings": "Einstellungen öffnen",
    "Also via the icon next to the clock.": "Geht auch über das Symbol neben der Uhr.",
    "Esc hides the values": "Esc blendet die Werte aus",
    "Esc still reaches the game and closes the stash there as usual.":
        "Esc geht trotzdem ans Spiel und schließt dort wie gewohnt den Stash.",
    "Press a key ...": "Taste drücken ...",
    "none": "keine",
    "Ctrl": "Strg",
    "Shift": "Umschalt",
    "Letters and digits only work together with Ctrl or Alt, otherwise you could no longer type them.":
        "Buchstaben und Zahlen gehen nur zusammen mit Strg oder Alt, sonst fehlen sie dir beim Schreiben.",
    "This key is required: it is the only way the program reads the stash.":
        "Diese Taste wird gebraucht: Nur mit ihr liest das Programm den Stash.",
    "You already use {key} for something else here.": "{key} benutzt du hier schon für etwas anderes.",
    "{keys} is already used by another program. Please choose a different key.":
        "{keys} ist schon von einem anderen Programm belegt. Bitte eine andere Taste wählen.",
    "Presets": "Vorlagen",
    "Default": "Standard",
    "Colorblind-friendly": "Farbenblind-freundlich",
    "Subtle": "Dezent",
    "Fire": "Feuer",
    "Ice": "Eis",
    "Low value": "Kleinkram",
    "Worth it": "Lohnt sich",
    "Valuable": "Wertvoll",
    "Very valuable": "Sehr wertvoll",
    "from": "ab",
    "everything below": "alles darunter",
    "Preview": "Vorschau",
    "Color for “{name}”": "Farbe für „{name}“",
    "Please enter numbers above 0, and “Valuable” must be higher than “Worth it”.":
        "Bitte Zahlen über 0 eintragen, und „Wertvoll“ muss höher sein als „Lohnt sich“.",
    "These colors are used for the price tags in the stash. The look of the windows is set under “Design”.":
        "Diese Farben gelten für die Preisschilder im Stash. Das Aussehen der Fenster stellst du unter „Design“ ein.",
    "Window design": "Design der Fenster",
    "Cosmic": "Kosmisch",
    "Animate stars": "Sterne bewegen",
    "Cosmic design only. Off: a still starry sky that saves a little CPU next to the game. If animation effects are turned off in Windows, the sky always stays still.":
        "Nur beim Design „Kosmisch“. Aus: stiller Sternenhimmel, spart etwas Rechenzeit neben dem Spiel. Sind in Windows die Animationseffekte aus, bleibt der Himmel immer still.",
    "The design applies to the value window, buttons and settings. The colors of the price tags in the stash are set under “Colors”.":
        "Das Design gilt für Wertefenster, Buttons und Einstellungen. Die Farben der Preisschilder im Stash stellst du unter „Farben“ ein.",
    "Stash total": "Stash gesamt",
    "No prices loaded yet.": "Noch keine Preise geladen.",
    "Remembered tabs": "Gemerkte Tabs",
    "Value at today's prices": "Wert mit heutigen Preisen",
    "Copy": "Kopieren",
    "Save as CSV …": "Als CSV speichern …",
    "Forget all": "Alle vergessen",
    "Really forget all?": "Wirklich alle vergessen?",
    "History from the second day": "Verlauf ab dem zweiten Tag",
    "No tabs yet. Open a stash tab in the game and press the scan key.":
        "Noch keine Tabs. Öffne im Spiel einen Stash-Tab und drück die Scan-Taste.",
    "{n} items": "{n} Items",
    "Tab forgotten.": "Tab vergessen.",
    "All tabs and the history have been forgotten.": "Alle Tabs und der Verlauf wurden vergessen.",
    "✓ Saved: {path}": "✓ Gespeichert: {path}",
    "Could not save: {e}": "Konnte nicht speichern: {e}",
    "Price hints": "Hinweise zu Preisen",
    "Sell tips (★) from": "Verkaufstipps (★) ab",
    "% rise in 7 days, when heavily traded": "% Anstieg in 7 Tagen, bei regem Handel",
    "Please enter a number from 1 to 1000 for sell tips.":
        "Bitte für den Verkaufstipp eine Zahl von 1 bis 1000 eintragen.",
    "Don't count items with low trade (~)": "Items mit wenig Handel (~) nicht mitzählen",
    "Their price is often an outlier. They stay in the list, but struck through and left out of the totals.":
        "Ihr Preis ist oft ein Ausreißer. Sie bleiben in der Liste, aber durchgestrichen und ohne Wert in den Summen.",
    "Shows market prices right in your Path of Exile 2 stash.":
        "Zeigt Marktpreise direkt im Stash von Path of Exile 2.",
    "What the program does": "Was das Programm tut",
    "Only when you press the scan key does it read the image of the game window exactly once, recognize the items in it and show their prices. It sends no input to the game, reads no game memory, changes no game files and never runs automatically, as Grinding Gear Games' rules for third-party programs require.":
        "Nur wenn du die Scan-Taste drückst, liest es genau einmal das Bild des Spielfensters, erkennt darin die Items und zeigt deren Preise an. Es sendet keine Eingaben ans Spiel, liest keinen Spielspeicher, verändert keine Spieldateien und läuft nicht automatisch. So verlangen es die Regeln von Grinding Gear Games für Programme neben dem Spiel.",
    "Your data": "Deine Daten",
    "The image is analyzed only on this PC and never uploaded. From the internet the program only downloads prices and icons from poe.ninja, about every 30 minutes, without sending anything about you.":
        "Das Bild wird nur auf diesem PC ausgewertet und nicht hochgeladen. Aus dem Internet lädt das Programm nur Preise und Icons von poe.ninja, etwa alle 30 Minuten, und schickt dabei nichts über dich mit.",
    "Prices": "Preise",
    "Estimates from poe.ninja based on recent trades. “~” means low trade, so the price can swing a lot. “?” means the item was not recognized with certainty. “★” is a sell tip. The trend compares with 7 days ago.":
        "Richtwerte von poe.ninja aus dem Handel der letzten Tage. „~“ heißt wenig Handel, der Preis kann stark schwanken. „?“ heißt, das Item wurde nicht sicher erkannt. „★“ ist ein Verkaufstipp. Der Trend vergleicht mit vor 7 Tagen.",
    "Use at your own risk.": "Nutzung auf eigenes Risiko.",
    "Now running in the background. Open your stash in the game and press {key}.":
        "Läuft jetzt im Hintergrund. Öffne im Spiel deinen Stash und drück {key}.",
    "Tab": "Tab",
    "Quad tab": "Quad-Tab",
    "Sub-page": "Unterseite",
    "Special tab": "Spezial-Tab",
    "Item": "Item",
    "Category": "Kategorie",
    "Count": "Anzahl",
    "Unit price (div)": "Stückpreis (div)",
    "Unit price (ex)": "Stückpreis (ex)",
    "Value (div)": "Wert (div)",
    "Value (ex)": "Wert (ex)",
    "7 days (%)": "7 Tage (%)",
    "Trade volume (div)": "Handel (div)",
    "Note": "Hinweis",
    "low trade": "wenig Handel",
    "not counted": "nicht gezählt",
    "Welcome to Stashify": "Willkommen bei Stashify",
    "Alt": "Alt",
    "Insert": "Einfg",
    "Delete": "Entf",
    "Home": "Pos1",
    "End": "Ende",
    "PageUp": "Bild auf",
    "PageDown": "Bild ab",
    "ScrollLock": "Rollen",
    "Pause": "Pause",
    "Standard": "Standard",
}
