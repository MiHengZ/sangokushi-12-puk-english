# Romance of the Three Kingdoms XII with Power Up Kit (Steam) — English Patch

An unofficial fan translation of **三國志12 with パワーアップキット**, sold on Steam as
*Romance of the Three Kingdoms XII with Power Up Kit* (Koei Tecmo), into English. The Steam release
is Japanese only, and the game never had an official English version. *RTK XII* is the twelfth game
in the series: you pick a ruler in 2nd–3rd century China, build up your cities and officers, and
unify the land through diplomacy, gambits and real-time battles.

> **Made with the help of an AI.** The translation was done with Claude (Anthropic) and
> reviewed in game by the patch author. Terms and names follow Koei's other English *Romance of the
> Three Kingdoms* releases where they exist. Corrections are welcome.

The patch contains no Koei Tecmo files: it builds the English files on your PC from your own copy
of the game, and leaves the Japanese game untouched and playable.

**[Download the latest release](../../releases/latest)**

> [!IMPORTANT]
> **Play in full screen at 1920x1080 or 1920x1200.** Only sizes 1920 pixels wide have been tested.
> Many windows were made wider to fit English text, so at smaller sizes, and in window mode, text
> may be cut off or overlap. You can set the size under **Startup Settings** in the launcher.

## Screenshots

| | |
|:-:|:-:|
| ![Main menu](docs/screenshots/01_main_menu.jpg) | ![Select Scenario](docs/screenshots/02_select_scenario.jpg) |
| Main menu | Select Scenario |
| ![Scenario introduction](docs/screenshots/03_scenario_intro.jpg) | ![City screen](docs/screenshots/04_city.jpg) |
| Scenario introduction | City screen |
| ![Tutorial](docs/screenshots/05_tutorial.jpg) | ![Council before a battle](docs/screenshots/06_council.jpg) |
| Tutorial | Council before a battle |
| ![Start of a battle](docs/screenshots/07_battle_start.jpg) | ![Battle](docs/screenshots/08_battle.jpg) |
| Start of a battle | Battle |

## What's translated

- Menus, windows, buttons and system messages
- Dialogue, historical events, battle messages and tutorials
- Officer biographies, the officer encyclopedia and the glossary (sorted alphabetically in English)
- Officer and city names, in pinyin with the family name first (Liu Bei, Cao Cao, Sun Quan)
- Item, skill, tactic and gambit names and their descriptions
- In-game graphics that contain text, including the animated battle banners
- Created and promoted officers: names can be typed on a Western keyboard, and the names the game
  generates are in English
- A bilingual launcher with a 日本語 / English switch

Windows were rearranged and widened where English needs more room.

## Installing

You need the Steam version of 三國志12 with パワーアップキット, Windows with the .NET Framework 4
(included in Windows 8, 10 and 11) and about 150 MB of free space.

1. Download `San12WPK_EN_Patch_<version>.zip` from the [Releases](../../releases) page and unpack
   it anywhere.
2. Run `San12WPK_EN_Patcher.exe`. It finds the game through Steam; if it doesn't, use
   **Browse...** to choose the folder that contains `San12WPK.exe`.
3. Press **Install**. The patcher checks your game files and builds the English files from them.
4. In Steam, right-click the game > **Properties** > **General** > **Launch Options**, and paste
   the line the patcher shows (it is already on your clipboard).
5. Press **Play** in Steam. In the launcher, pick **English** in the list at the top right, open
   **Startup Settings**, and choose **Full screen** at 1920x1080 or 1920x1200.

If the patcher says a file differs from the Steam version, run Steam's
**Verify integrity of game files** and try again.

**Uninstalling:** run `San12WPK_EN_Patcher.exe`, press **Uninstall**, and clear the Launch Options
in Steam.

**Updating from 1.0:** close the game, run the new patcher and press **Install**. You don't need to
uninstall first, and the Launch Options stay the same.

## Graphics and audio output

The original game draws its picture in a way that overlays and game recorders cannot see. Since
version 1.1, the English version shows it through Direct3D 11 instead, so the Steam overlay and
recorders such as the Nvidia app work with it. The picture itself looks the same.

You can change the output under **Startup Settings** in the launcher, with **English** selected:

| Graphics output | |
|---|---|
| **Direct3D 11** (default) | For the Steam overlay and game recording |
| **Direct3D 9** | Try this if Direct3D 11 causes problems |
| **Classic Windows (GDI)** | The way the original game draws |

| Audio output | |
|---|---|
| **Direct** (default) | Skips the sound effects of Windows and the sound driver. On some laptops, call noise cancelling spoils the music while a recorder uses the microphone; this avoids it |
| **Normal** | Keeps those effects, such as an equalizer |

These settings only affect the English version. If something goes wrong, `RTK12_EN.log` in the game
folder shows which output was used; please attach it to your report.

## Save games

Both versions use the same save folder. Use separate slots for each: saves made in the English
version contain English names, which the Japanese version cannot show correctly.

Long names you type in the English version are kept in `RTK12_EN_names.dat` in the game folder.
Don't delete it, and copy it along with your saves if you move to another PC.

## How it works

The patcher adds new files next to the game and changes none of the originals:

- `San12WPK_EN.exe` — the English game program, rebuilt from your own `San12WPK.exe`
- `RTK12_EN.dat` — English graphics
- `RTK12_EN.dll` — graphics, video and audio output of the English version
- `PK\EN\` — English messages and scenarios
- `San12WPK_EN_Launcher.exe` — the bilingual launcher

The release's `San12WPK_EN.patch` holds only instructions to copy parts of your original files,
plus the new English data, so no Koei file is distributed.

## Known issues

- Sizes other than 1920 pixels wide, and window mode, are untested (see above).
- Not translated: the title logo, the text inside videos (such as the ones played by gambits), the
  Collab Works pages, and the manual opened from the launcher.
- Windows Security (Defender) may report the launcher, the patcher or `RTK12_EN.dll` as a
  trojan, because they are small and unsigned. Their source code is in every release zip and in this repository. If
  one gets quarantined, restore it under Windows Security > Virus & threat protection >
  Protection history.

Bug reports with a screenshot, your screen size and a note of where it happened are welcome in
[Issues](../../issues).

## For developers

This repository holds the English translation tables and the tools that build the patch. It does
not contain the game, its program or its data files.

| Path | Contents |
|---|---|
| `tr/` | Translation tables: interface, dialogue, events, biographies, item and scenario names |
| `glossary/` | Glossary of game terms |
| `src/` | Source of `RTK12_EN.dll` (C): Direct3D output, video player, sound |
| `tools/` | Python tools: archive codecs, message and font builders, EXE patches, graphics, patch builder |
| `release/San12WPK_EN_Patch_<version>/source/` | Source of the patcher and launcher of the current release, with `build_release.bat` |
| `NOTES.md` | Technical notes: file formats and how the parts fit together |

## Credits

- Translation and hacking: **Motrini**, made with Claude
- English text is drawn with [EB Garamond](https://github.com/octaviopardo/EBGaramond12) by Georg
  Duffner and Octavio Pardo (SIL Open Font License)
- Videos are played with [FFmpeg](https://ffmpeg.org) 6.1.2, used under the GNU LGPL 2.1 (license and
  build steps in `src/`)
- Romance of the Three Kingdoms XII with Power Up Kit © Koei Tecmo. This is an unofficial fan
  project, not affiliated with or endorsed by Koei Tecmo. 三國志 and Romance of the Three Kingdoms
  are trademarks of Koei Tecmo Games Co., Ltd. You need your own copy of the game to use this patch.
