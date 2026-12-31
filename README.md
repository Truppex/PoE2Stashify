<p align="center">
  <img src="docs/images/logo.png" width="120" alt="Stashify logo">
</p>

<h1 align="center">Stashify</h1>

<p align="center">
  Market prices right in your <b>Path of Exile 2</b> stash. Press one key, see what everything is worth.
</p>

<p align="center">
  <a href="https://github.com/Truppex/PoE2Stashify/releases/latest"><b>⬇ Download the latest version</b></a>
</p>

---

![Stashify in the game](docs/images/in-game.png)

## What it does

- **Price tags on every item** in the open stash tab, colored by value, with prices from [poe.ninja](https://poe.ninja).
- **Value window:** all items of the tab sorted by value, with count, unit price, 7-day trend and a small price chart.
- **Stash total:** the value of every tab you have read, at today's prices, and the change since yesterday.
- **Sell tips (★):** items that rose strongly in the last 7 days and trade a lot.
- **Copy or export:** one click copies the table for Excel or Discord, the settings can save a CSV.
- **Two designs:** a clean standard look and "Cosmic", with an animated starry sky.
- **English and German** interface.

| Standard design | Cosmic design |
|---|---|
| ![Standard](docs/images/value-window-standard.png) | ![Cosmic](docs/images/value-window-cosmic.png) |

## How to use it

1. Download `Stashify.zip` from the [releases](https://github.com/Truppex/PoE2Stashify/releases/latest), unzip it and run `Stashify.exe`. No installation needed.
2. Open your stash in the game (windowed or borderless, no HDR) and press **F7**.
3. After switching tabs, press **F7** again. **Esc** hides the values.

Settings and Quit are in the icon next to the clock.

> Windows may show *"Windows protected your PC"* because the EXE is not signed. Click **More info** and then **Run anyway**.

## Fair play

Stashify only **reads the screen, once per key press**. It never scans by itself, sends no input to the game,
does not read game memory and uploads nothing. The only things it downloads are prices and item icons from poe.ninja.

This product isn't affiliated with or endorsed by Grinding Gear Games in any way. Use at your own risk.

## Good to know

- Prices are estimates from recent trades. "~" means low trade, so the price can swing a lot. "?" means the item was not recognized with certainty.
- Uniques, waystones, flasks, relics and tablets have no fixed price on poe.ninja and are not valued.
- Quad tabs and gem levels are not always recognized correctly yet.
- Tabs are recognized by their content, because tab names cannot be read. If you rearrange a tab completely, it counts as a new one; you can forget old entries under *Settings > Stash*.
- Settings, prices and the remembered stash are stored in `%APPDATA%\Stashify`.

<p>
  <img src="docs/images/settings-design.png" width="49%" alt="Design settings">
  <img src="docs/images/settings-stash.png" width="49%" alt="Stash total settings">
</p>

## Building it yourself

Needs Python 3.11 on Windows.

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python overlay.py                       run from source
.venv\Scripts\python build.py                         build dist\Stashify.exe and dist\Stashify.zip
```

## License

Stashify © 2027 Truppex, released under the [MIT license](LICENSE): you may use, change and share it freely,
as long as the license text with my name stays included.

Slot positions of the special stash tabs come from [Exile-UI](https://github.com/Lailloken/Exile-UI) by Lailloken
(MIT license, see [LICENSE-Exile-UI.txt](LICENSE-Exile-UI.txt)).
