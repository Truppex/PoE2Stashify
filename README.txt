Stashify 1.3 (Beta)
===================
Shows what your items are worth, right in your Path of Exile 2 stash.
The interface is in English by default; German is available under Settings > General > Language.

START
1. Run Stashify.exe from wherever you like. It is a single file, no installation needed.
   Starting takes a few seconds because the EXE briefly unpacks itself to a temporary folder.
2. On first start, choose language, colors, hotkeys and design, or use the defaults.
3. Open your stash in the game and press F7. After switching tabs, just press F7 again to
   read the new tab. Esc hides the values (the game still receives Esc).

The game must run windowed or borderless, without HDR.
Settings and Quit: icon next to the clock (maybe behind the small arrow).

VALUE WINDOW
- Top: total value of the tab, the same in the other currency and the 7-day change.
- Stash total: value of all tabs you have read, at today's prices, and the change since
  yesterday (or since the last day you read your stash).
- Category shares and sell tips (★): items that rose strongly in 7 days and trade a lot.
- Table: rank, count, unit price, 7-day trend and value, most valuable first.
- Hover a row: the items are outlined in the stash, details appear at the bottom.
- Button ⧉ at the top right copies the table, e.g. to paste into Excel or Discord.
- "~" = low trade, price fluctuates.  "?" = uncertain match.  "★" = sell tip.

GOOD TO KNOW ABOUT THE STASH TOTAL
- The program cannot read tab names. It recognizes a tab by its content (same items in the
  same places). If you rearranged a tab almost completely, it counts as a new tab; forget the
  old entry under Settings > Stash with ✕.
- Special tabs (Currency, Essence, Fragments ...) are recognized by their kind, so several tabs
  of the same kind count as one.

NOTES
- Still in development: bugs and wrong values can happen.
- Windows may warn on first start because the program is not signed.
- Prices come from poe.ninja and are estimates. Uniques, waystones, flasks, relics and tablets
  have no fixed price there and are not valued.
- Quad tabs and gem levels are not always recognized correctly.
- The program reads the screen only once per key press to recognize the items. It sends no
  input to the game and uploads nothing.
- This product isn't affiliated with or endorsed by Grinding Gear Games in any way. Use at your own risk.
- Settings, prices and the remembered stash are stored in %APPDATA%\Stashify.
  To remove everything, delete that folder and the program folder.
- The program used to be called "PoE2 Stash-Werte". On first start Stashify takes over settings and stash from
  %APPDATA%\PoE2-Stash-Werte; the old folder stays untouched and can be deleted afterwards.

Stashify © 2027 Truppex, MIT license (see LICENSE): free to use and change, as long as the license text
with my name stays included.

Slot positions in special tabs: Exile-UI by Lailloken (MIT license), see LICENSE-Exile-UI.txt.
