# Technical notes

Game folder: `San12WPK` (32-bit program). The game reads the `PK\` versions of Msg, Font, Event and Scenario.
The tools were written for a Linux workspace: several contain fixed paths to the game files and fonts that must be
adapted before they run elsewhere.

## Building
1. `tools/unsteamstub.py <game>/San12WPK.exe work/San12WPK_unpacked.exe`: working copy of the program (the original is never changed)
2. `tools/build_msg.py`, `build_ev.py`, `dlg.py`: message files from `tr/`; `build_scen.py`, `build_names.py`: scenarios and names
3. `tools/relabel*.py`, `captions.py`, `citytags.py`: English pictures from the game's own atlases
4. `tools/build_exe.py work/San12WPK_unpacked.exe out/San12WPK_EN.exe out/font_meta.json tr/all_exe.tsv`: the English program
5. `src/ffmpeg.sh`, then `src/build.sh`: `RTK12_EN.dll` (MinGW-w64, FFmpeg 6.1.2)
6. `tools/mkpatch.py <exe> <patch file> <version>`: `San12WPK_EN.patch` (needs `srcs.py` run first, and `pdiff.c` compiled as `pdiff.so`)

## Side-by-side files
- `San12WPK_EN.exe` opens the original archives, then points the entries of the replaced pictures at `RTK12_EN.dat`:
  `R12E`, count, 0, 0, then count x (archive, entry, offset, size); data after 4096 bytes. See `overlay()` in `build_exe.py`.
- Messages and scenarios are read from `PK\EN\` instead of `PK\Msg\` and `PK\Scenario\`.
- `San12WPK_EN.patch` (`RTK12PA1`): copy/add deltas against the player's own files, each checked with SHA-256.

## RTK12_EN.dll (picture, videos, sound)
- Loaded by a small stub in `San12WPK_EN.exe` just before the main window is made; without the DLL the game runs as the original does.
- The game shows its picture with a single BitBlt. The DLL redirects it to a canvas that a thread of its own presents
  with Direct3D 11 (flip model) or Direct3D 9. Steam's overlay library is loaded before the window exists.
- Videos: the game uses an MCI window (`MCIWndCreateA`). The DLL answers the same messages and decodes the files with FFmpeg.
  Most of the `.wmv` files are really AVI files (WMV3 with IMA ADPCM sound), which Windows' own WMV reader rejects.
- Sound: raw WASAPI streams, so that sound effects of Windows and the driver are skipped.
- Settings in `San12WPK_EN_Launcher.ini`, section `[Output]`: `Direct3D` = 1 (11), 2 (9), 0 (GDI); `SoundRaw` = 1, 0;
  `SteamOverlay` = 1, 0. Log: `RTK12_EN.log`.

## Names
- Officer names are 2-byte codes that the English program expands from its own table, so they fit the original name fields.
  The codes end up in save files: new ones may only be added at the end (`build_names.py`).
- Names typed by the player are 4-byte tokens; the text itself is in `RTK12_EN_names.dat`.

## Text sources
| Source | Entries | Content |
|---|---|---|
| S12MSG00 | 512 | pronoun / speech-form scripts (I, we, my lord... per personality) |
| S12MSG01 | 1,902 | system messages, confirmations, battle shouts |
| S12MSG02 | 1,567 | event, diplomacy and advisor messages |
| S12MSG03 | 1,004 | officer biographies |
| S12MSG04 | 711 | item descriptions, encyclopedia / help |
| S12MSG05 | 2,976 | scenario event dialogue |
| EXE .rdata | ~1,850 | menus, labels, stat names, scenario titles, city names |
| Scenario*.dat | 18 files | ILNK archive, 15 blocks each, XOR-obfuscated (officer/item names likely here) |
| Event ECF00000.SES | 1 | 'SCES' event script, encrypted |
| Data\UI, PK\Data\UI | ~300 | button/caption graphics (.g1t/.LZP) with Japanese lettering |

## Message format
- u16 count, count x u32 offsets, Shift-JIS text, entries padded with 0x05.
- Hiragana stored as half-width katakana; 'K' ... 'H' switch to/from real katakana.
  ASCII letters are used as control codes (K, H, J, C, S, X ...), so English text needs its own encoding.
- Other codes: 0x0A newline, 0x96 nn x (colour/style), [IHnnnnnnnn ...] encyclopedia links, 0x02/0x82 variables.

## Font
- PK\Font\F_FONTJ.s12: u32 count N (7,837), N x u16 Shift-JIS codes (double-byte characters),
  then three size sections back to back: 20 px, 24 px, 64 px (data starts 0x3D3E; 2 spare bytes at the end).
- Each section: 186 half-width glyphs (s/2 x s; slot 0 = 0x20, ASCII 0x20-0x7E then half-width kana and
  pre-voiced kana), then N full-width glyphs (s x s). 4 bits per pixel (16 grey levels), low nibble = left pixel.
  Section bytes = s*s*(186/4 + N/2): 20 px 1,586,000; 24 px 2,283,840; 64 px 16,240,640.
- Latin letters therefore already exist but in fixed half-width cells -> needs proportional widths in the EXE.
