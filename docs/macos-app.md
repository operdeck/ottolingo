# Ottolingo als macOS-app

De repo kan een echte macOS-app met eigen Dock-icoon bouwen:

```bash
uv run python scripts/install_macos_app.py --force
```

Dat schrijft `~/Applications/Ottolingo.app` en print hoe je hem installeert. De app
serveert op **http://localhost:8601**, zodat hij niet botst met andere Streamlit-apps
(8501 is de standaard, 8600 is Chrono Groove); met `--port` kies je een andere poort.
Sleep de app in de Dock (of open hem via Launchpad). Uitlopen doe je met *Stop* in het
Dock-menu; dat stopt ook de server.

Deze launcher vervangt de Automator-app *Start Ottolingo*, die alleen een Terminal
opende met `uv run streamlit run app.py`. Die is verwijderd; `start.sh` blijft bestaan
voor ontwikkeling.

## Waarom een script-only `.app` blijft stuiteren

macOS verwacht dat een GUI-app klaar is met starten. Een bundle waarvan de executable
een langlopend shellscript is, meldt dat nooit, dus het Dock-icoon blijft stuiteren —
en als het script zijn werk verkeerd achtergrondt, kan de app daarna alleen nog met
Force Quit weg. De gegenereerde bundle vermijdt beide problemen met een **stay-open
AppleScript-applet** (`osacompile -s`):

1. De app rondt het starten normaal af.
2. `on run` start de Streamlit-server op de achtergrond, onthoudt de PID en keert
   terug — de app is dus meteen weer responsief.
3. `on quit` plant een kill voor die PID en sluit daarna direct af.

De serverlog staat in `/tmp/ottolingo.log`; mislukt de start, dan schrijft de
AppleScript de fout naar `/tmp/ottolingo-error.txt`. Een browsertab sluiten stopt de
app niet — gebruik *Stop* in de Dock.

## Icoon en herbouwen

Het script genereert een icoon van 1024 px (diepgroen-teal tegel, crème hiragana **あ**,
oranje voortgangsbalk met drie stippen), zet het om naar `.icns` en vervangt daarmee de
standaard-iconen van de AppleScript-applet. Het teken staat als `ICON_GLYPH` bovenin
`scripts/install_macos_app.py`; vervang het door een ander Japans of Arabisch teken en
herbouw. Herbouw ook nadat je de repo hebt verplaatst of de launcher hebt aangepast:

```bash
uv run python scripts/install_macos_app.py --repo /pad/naar/ottolingo --force
```

Blijft de Dock een oud icoon tonen? Voer één keer `killall Dock` uit.

Vereist: macOS met `osacompile`, `sips` en `iconutil` (allemaal ingebouwd) plus Pillow,
dat via de dependencies is geïnstalleerd.

Voor debuggen respecteert de stub `OTTOLINGO_APP_PORT` en `OTTOLINGO_APP_HEADLESS=1`,
zodat je hem vanuit een terminal kunt starten zonder browser.
