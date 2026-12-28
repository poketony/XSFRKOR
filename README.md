<p align="center">
  <img width="472" height="152" alt="LNCH_TITLE_0001_KOR" src="https://github.com/user-attachments/assets/2020a7c4-6e46-4ce7-a5fd-c8ef8894cc04" />
</p>

<h1 align="center">XSFRKOR</h1>

<p align="center">
  <strong>제노사가 프릭스 한국어화</strong><br>
  Xenosaga Freaks · Korean Localization and PS2 Asset Tools<br>
  PlayStation 2 · Japan · <code>SLPS-25353</code>
</p>

『제노사가 프릭스』는 『제노사가 에피소드 I』의 등장인물과 세계를 조금 다른 각도에서 만나 볼 수 있는 작품입니다. 엘자에서 벌어진 하루를 여러 사람의 시점으로 따라가기도 하고, 익숙한 인물의 이름으로 낱말 퍼즐을 풀기도 합니다. 다음 작품인 『제노사가 에피소드 II』의 초반부도 미리 즐겨 볼 수 있습니다.

| 수록 콘텐츠 | 한국어로 옮긴 부분 |
| :--- | :--- |
| **제노코미** · 같은 시간에 다른 일행은 뭘 하고 있었을까요? 주인공을 바꿔 가며 하나의 사건을 여러 시점에서 읽는 이야기입니다. | 시나리오 7편의 대사와 선택지, 장소명, 메뉴, 그림으로 표시되는 대사와 퀴즈 자료를 옮겼습니다. |
| **제노피탄** · 글자 조각을 놓아 가로세로로 단어를 만드는 퍼즐입니다. 혼자서도, 둘이서도 즐길 수 있습니다. | 한글로 단어를 만들 수 있도록 판마다 주어지는 글자와 사전, 단어 판정을 바꿨습니다. 플레이 방법과 클리어 조건, 결과 화면도 한국어로 볼 수 있습니다. |
| **엔사이클로피디아** · 인물과 용어를 찾아보고 설명 속의 관련 항목을 따라가며 읽는 사전입니다. | 201개 항목의 표제어와 짧은 소개, 본문을 옮기고 관련 항목으로 이어지는 링크를 맞췄습니다. |
| **에피소드 II 체험판** · 다음 이야기의 도입부와 달라진 전투를 직접 체험할 수 있습니다. | 프릭스에 수록된 분량의 대사, 전투와 메뉴, 튜토리얼, 자막, 그래픽을 작업했습니다. 에피소드 II 본편은 포함되지 않습니다. |

제노코미를 번역하면서는 같은 대화를 양쪽 인물의 시점에서 번갈아 읽어 봤습니다. 한쪽에서만 자연스러운 말을 덧붙이면 다른 쪽에서 같은 장면을 다시 만났을 때 앞뒤가 맞지 않곤 했거든요. 반대로 같은 말이라도 말하는 사람과 듣는 사람에게 다르게 들리는 대목은 그 차이를 살렸습니다.

제노피탄에서는 설명에 쓴 단어를 직접 놓아 보는 일이 중요했습니다. 가령 ‘플레이’의 ‘플’ 아래에 ‘랜’을 놓으면 세로로 ‘플랜’이 됩니다. 이렇게 만든 단어도 사전에서 뜻을 찾아볼 수 있도록 했습니다.

이 프로젝트는 팬들이 독립적으로 진행한 비공식 한국어화 작업입니다. 빌드하려면 직접 준비한 일본판 원본이 필요합니다.

**English summary.** XSFRKOR contains the Korean translation sources, artwork and asset builder for the Japanese PS2 release of *Xenosaga Freaks*. It covers the launcher, Xenocomi, Xenopittan, the encyclopedia and the bundled Episode II trial. This unofficial project requires your own copy of the game. The builder produces replacement files, not a playable ISO.

## Contents

- [Project status](#project-status)
- [Quick start](#quick-start)
- [Repository map](#repository-map)
- [Builder commands](#builder-commands)
- [Editing guide](#editing-guide)
  - [Launcher and system menus](#launcher-and-system-menus)
  - [Xenocomi](#xenocomi)
  - [Encyclopedia](#encyclopedia)
  - [Xenopittan](#xenopittan)
  - [Graphics and save icons](#graphics-and-save-icons)
  - [Fonts and encodings](#fonts-and-encodings)
  - [Episode II trial](#episode-ii-trial)
  - [Optional ending video](#optional-ending-video)
- [Build outputs and reuse](#build-outputs-and-reuse)
- [Verification](#verification)
- [Troubleshooting](#troubleshooting)
- [Acknowledgements](#acknowledgements)

## Project status

The Korean introduction describes what was localized. The table below distinguishes that work from the checks a contributor can reproduce. Scenario and puzzle playthroughs informed the edits; neither those sessions nor the automated checks establish coverage of every branch on a physical PS2.

| Area | Repository evidence | Check in the game |
| --- | --- | --- |
| Launcher | System messages, labels, title and option artwork | Open each mode and return to the launcher. Check the encyclopedia unlock notice. |
| Xenocomi | Seven SCEN editors, choice and resume checks | Compare a shared scene from two perspectives. Save, reload and try both choices. |
| Encyclopedia | 603 translated fields and 718 link occurrences across 201 entries | Compare the list preview with the detail page. Follow a highlighted term and return. |
| Xenopittan | 32 solo/practice boards, 48 versus boards and a 958-syllable tile alphabet | Place a word, check its definition and compare the objective before and during play. |
| Episode II trial | 132 scene/tutorial script editors, menu tables, field and battle data, captions and graphics | Check dialogue, a tutorial popup, battle lists, pause prompts and the transition out of the trial. |

## Quick start

Use **Windows, Python 3.12 and PowerShell**. Run commands from the checkout root. The Python commands also work in Command Prompt; use `Rebuild.bat` there instead of PowerShell's `.\Rebuild.bat`. The variable assignments and file checks below are PowerShell syntax.

### Step 1: Prepare the inputs

- Supply a clean Japanese **SLPS-25353** disc image. The [disc inventory](tools/build_data/disc-inventory.json) identifies the supported dump. A patched image is not a substitute.
- The default fonts are `a고딕16.ttf` and `a고딕14.ttf` in `%LOCALAPPDATA%\Microsoft\Windows\Fonts`. For a single alternate Korean font, see [Builder commands](#builder-commands).
- Install the [pinned Python dependencies](tools/requirements.txt) into the interpreter you will use for the build.

```powershell
python --version
python -m pip install -r tools/requirements.txt
python -B tools/rebuild_assets.py prepare --iso ".\local\Xenosaga Freaks (Japan).iso"
```

Replace the example ISO path with yours. Preparation reads the disc and materializes only the [584 required inputs](tools/build_data/required-originals.json) (about 168 MiB). It checks size, SHA-256 and disc layout. It does not duplicate the full disc or the full trial archives.

### Step 2: Choose the trial ending

> [!IMPORTANT]
> The checkout includes **`video/EXP/t010700_KOR.srt` but not the MP4**. A subtitle file alone causes both verification and rebuilding to stop. Choose one path before proceeding.

**Keep the original movie:** temporarily rename the tracked SRT locally, without deleting it. Run this once, only when the MP4 is absent. Leave the SRT parked for subsequent builds without the video. Do not commit the rename.

```powershell
Rename-Item -LiteralPath '.\video\EXP\t010700_KOR.srt' -NewName 't010700_KOR.srt.off'
```

**Replace the movie:** keep the SRT in place, supply the matching video, fonts and tools, and follow [Optional ending video](#optional-ending-video). To undo the local rename, rename `t010700_KOR.srt.off` back to `t010700_KOR.srt`.

### Step 3: Edit one encyclopedia preview

Open [text/DATABASE.txt](text/DATABASE.txt) as UTF-8. Find `[000-SHORT]`. Keep its ID, Japanese source and delimiters intact. For a reversible test, change only the line breaks in the Korean field:

```text
[KOR]
「원형」을 뜻한다.
2년 전에 폭주한
KOS-MOS를
이렇게 부른다.
[END]
```

This changes only the list preview. Do not paste a second block or change the corresponding BODY. Skip the edit for a build of the checked-in translation.

### Step 4: Check and build

```powershell
.\Rebuild.bat --verify --no-pause
```

Wait for success before continuing. Verification runs the pipeline without publishing replacement game files. Then run:

```powershell
.\Rebuild.bat --no-pause
(Get-Content -Raw -Encoding UTF8 .\build.json | ConvertFrom-Json).outputs |
    Where-Object path -eq 'DTB/DTB.ELF'
```

Look for `rebuilt/DTB/DTB.ELF`. Apply **all** files listed in the successful manifest to a separate game workspace as described [below](#build-outputs-and-reuse). After repacking, open the encyclopedia and select **아키타입**. The test preview should break after **뜻한다.**; the full article should be unchanged. Restore the original line break and rebuild before distributing your own edits.

## Repository map

| Location | Role | Ownership |
| --- | --- | --- |
| [text](text) and [text/EXP](text/EXP) | UTF-8 editors with IDs, control codes and source references | Tracked translation inputs |
| [graphics](graphics) and [graphics/EXP](graphics/EXP) | Reference artwork and Korean replacements | Edit the replacement, not the reference |
| [tools/freaks](tools/freaks) | Readers, encoders, runtime patches and validators | Called by the root builder |
| [tools/build_data](tools/build_data/README.md) | Original manifests, character maps, trial fonts and puzzle data | Tracked; no sibling game repository required |
| [video/EXP](video/EXP) | Ending subtitle sources and optional local movie inputs | MP4, encoding tools and subtitle fonts supplied separately |
| `unpacked/` and `decompressed/` | Original executables, archives and selected decoded members | Private, read-only baselines after preparation |
| `rebuilt/`, `build.json`, `.build-cache/` | Replacement files, publication manifest and validation records | Generated locally; only manifest-listed game files go into the game |

## Builder commands

[Rebuild.bat](Rebuild.bat) wraps [rebuild_assets.py](tools/rebuild_assets.py). The [workspace dispatcher](tools/freaks/asset_workspace.py) routes the following commands. Use **one** preparation source, not both.

| Command from the root | Behavior |
| --- | --- |
| `python -B tools/rebuild_assets.py prepare --source-tree "..\prepared-copy"` | Alternative to ISO preparation. Point to a verified checkout containing both original trees. Matching inputs are retained; conflicting bytes stop preparation. |
| `python -B tools/rebuild_assets.py extract` | Validate existing editors and supply missing reference TXT/PNG files from prepared originals. Does not overwrite translations. Not needed for a normal checkout. |
| `python -B tools/rebuild_assets.py verify` | Run full validation without relying on the previous successful build for unit reuse. Does not publish to `rebuilt/`. |
| `python -B tools/rebuild_assets.py rebuild` | Build changed units, reuse verified outputs where possible and publish a new manifest. Equivalent to double-clicking the batch file with default fonts. |

To override **both** the shared and MINI fonts, pass a Korean TTF/OTF to both Python commands. This does not affect EXP. The batch wrapper takes a font **path** as its first argument for rebuilding, not a literal `--font` switch.

```powershell
python -B tools/rebuild_assets.py verify --font ".\local\Korean.ttf"
python -B tools/rebuild_assets.py rebuild --font ".\local\Korean.ttf"
```

## Editing guide

The modules linked below are stages of the same builder. Unless noted otherwise, edit the named input, then run **verify** and **rebuild** from the root. Paths in output examples are relative to `rebuilt/`.

In paired editors, keep IDs, source hashes, `[JPN]`, control tokens and delimiters. Edit only `[KOR]`. An empty translation generally retains the original bytes, not necessarily the original appearance: a replacement font may reuse the Japanese glyph slot. Follow the file header for line breaks and exceptions.

### Launcher and system menus

| Input under `text/` | What it controls | Output |
| --- | --- | --- |
| [SYSTEM_LNCH.txt](text/SYSTEM_LNCH.txt), [SYSTEM_ADV.txt](text/SYSTEM_ADV.txt) | Save, load, format and option prompts | `SLPS_253.53`, `ADV/ADV.ELF` |
| [LABELS_LNCH.txt](text/LABELS_LNCH.txt) | Centered encyclopedia unlock notice | `SLPS_253.53` |
| [LABELS_ADV.txt](text/LABELS_ADV.txt) | Character selection, locations, movement and exit prompts | `ADV/ADV.ELF` |

The [system editor](tools/freaks/system_text.py) and [label editor](tools/freaks/ui_labels.py) handle embedded strings. Preserve control sequences and check the entire composed prompt, not just the translated fragment. Do not center labels with extra spaces: the [triangle menu](tools/freaks/adv_menu_center.py) uses the translated widths. Check the highlighted row and the YES/NO cursor independently.

### Xenocomi

Edit [SCEN00.txt](text/SCEN00.txt) through [SCEN06.txt](text/SCEN06.txt). The [scenario builder](tools/freaks/adv_text_tool.py) produces uncompressed `ADV/DAT00/SCENxx.DAT` files. Keep the matching executable and font from the same build.

- Use actual line breaks, not a literal `\n`. In a choice, a new line means a new option. Preserve the order of choices and the wait and style controls.
- `DUP` and `IDUP` comments help locate repeated or related scenes. Compare speakers and context before copying an edit across routes.
- The [layout check](tools/freaks/adv_layout.py) allows 512 px per line and up to three body lines for named dialogue. The wider check is 600 px. It does not wrap for you. Keep a single full-width indent distinct from alignment padding. See the [control-code examples](text/README.md).
- [Resume handling](tools/freaks/adv_resume.py) checks saved script positions against the loaded SCEN. It can recover some positions inside moved messages or choices and reject invalid offsets. An old offset landing on another valid command is ambiguous. Use a fresh save for cross-build testing.

### Encyclopedia

[DATABASE.txt](text/DATABASE.txt) feeds [database_text.py](tools/freaks/database_text.py). Article text and link metadata go into `DTB/DTB.ELF`; typography also depends on `DTB/DAT00/GOTHIC.DAT`. Editing the database does **not** redraw pictures of its pages in Xenocomi.

| Field | Display | Maximum lines | Width per line |
| --- | --- | ---: | ---: |
| `TITLE` | Entry name | 1 | 280 px |
| `SHORT` | Preview below the portrait | 4 | 280 px |
| `BODY` | Scrollable article | 15 | 600 px |

Translate the label in `[LINK:068]KOS-MOS[/LINK]`, keeping the target and link order intact. The encoder recalculates byte offsets. Links cannot nest, overlap, split a character or span a line. Each article can have at most 16 links. A highlighted line must fit **128 bytes**, counting four extra bytes per link and one terminator, even if its pixel width fits.

[Justification](tools/freaks/database_justify.py) distributes unused width across eligible spaces except at paragraph ends. Avoid short interior lines with few spaces. Check the detail view after editing: a line can pass the width check and still look too loose.

**Screens captured inside the story.** [ADV_ADSBG_0100_KOR.png](graphics/ADV_ADSBG_0100_KOR.png) through [0119](graphics/ADV_ADSBG_0119_KOR.png) are 10 pairs of static images. For this set we used Korean captures for the headings and text while retaining the original portraits, controls and frames. Even IDs use sepia; odd IDs use the dimmed treatment. Compare [Allen](graphics/ADV_ADSBG_0104_KOR.png) and [MOMO's second page](graphics/ADV_ADSBG_0119_KOR.png) with the corresponding article pages, including the clues at the bottom. After an article changes, capture the relevant page again and update both images manually.

### Xenopittan

The puzzle recognizes Korean syllable sequences, not just Korean labels over the Japanese game. [Campaign assembly](tools/freaks/mini_campaign/build_958.py) joins the following inputs. Keep `MINI/MINI.ELF` and `MINI/WWROM.DAT` together.

| Input | Edit here |
| --- | --- |
| [MINI_SYSTEM.txt](text/MINI_SYSTEM.txt) and [MINI_DICTIONARY.txt](text/MINI_DICTIONARY.txt) | Interface text, result messages and original dictionary definitions. Follow the single-line field rules. |
| [StagesKorean.toml](tools/build_data/mini/StagesKorean.toml) and [VersusKorean.tsv](tools/build_data/mini/VersusKorean.tsv) | Solo/practice and versus layouts, tile supplies and conditions |
| [CampaignWords.tsv](tools/build_data/mini/CampaignWords.tsv) and [XenosagaWords.txt](tools/build_data/mini/XenosagaWords.txt) | Recognized words, definitions and series terminology |
| [CampaignWordIds.tsv](tools/build_data/mini/CampaignWordIds.tsv) | Stable discovery IDs referenced by saves. Do not renumber existing words. |
| [DemoKorean.json](tools/build_data/mini/DemoKorean.json) | Demo data. Recheck recorded moves if a board changes. |

For a new word, check that every syllable is playable on the intended board and that the definition fits the result panel. The 958 active tiles are a subset of the font repertoire. Run full verification for the [campaign checks](tools/freaks/mini_campaign/verify_958.py). In play, test the accepted move and a rejected one, then check the discovery record. A tutorial demonstration is not a substitute for a playable board test.

### Graphics and save icons

Save a sibling replacement such as `graphics/LNCH_TITLE_0001_KOR.png` beside the reference PNG. Work at the original canvas size and retain transparency and sprite boundaries. PSDs are working files, not build inputs. Use truecolor PNGs; an indexed game texture does not require an indexed editor file.

| Family | Conversion and destination |
| --- | --- |
| `LNCH_*`, `ADV_*`, `DTB_*` | The [graphics pipeline](tools/freaks/graphics_pipeline.py) converts [TM++ textures](tools/freaks/tmpp.py) and repacks GRP files under the mode's `DAT00/`, with corresponding executable metadata. For example, `ADV_ADSBG_0104_KOR.png` goes into `ADV/DAT00/ADSBG.GRP`. |
| `MINI_SPR_*` | [MINI sprites](tools/freaks/mini_graphics.py) feed the MINI pair. Sprites 159 and 160 share the 159 editor. Check assembled words and shadows in motion. |
| [SAVE_ICON_SUBTITLE_KOR.png](graphics/SAVE_ICON_SUBTITLE_KOR.png) | A 43 × 9 opaque RGB/RGBA subtitle for both `LNCH/DAT00/ICON.ICO` and `ADV/DAT00/ICON.ICO`. The [icon builder](tools/freaks/save_assets.py) preserves the model and animation. |
| [MINI_SAVE.txt](text/MINI_SAVE.txt) | Separate PS2 browser title. The browser does not load the game's Hangul font; use supported Latin or Japanese text. |

For the 20 encyclopedia images, the original palettes were sufficient. We compared decoded pixels with the edited RGBA images after compression and decompression and checked the original texture headers. That round trip checks storage fidelity; it cannot detect a wrong page or a cropped sprite in the game's draw calls.

### Fonts and encodings

| Path | Font source | Encoding and constraints |
| --- | --- | --- |
| [Shared GOTHIC](tools/freaks/font_tool.py) | a고딕16, 17 px in 20 × 20 cells | Korean syllables use mapped Shift-JIS slots. Apply the matching `GOTHIC.DAT` under LNCH, ADV and DTB. |
| [MINI](tools/freaks/mini_font.py) | a고딕14, 14 px in 16 × 16 cells | Korean text uses two-byte EUC-KR values. Playable tiles have their own mapping. |
| [EXP](tools/build_data/exp/fixed-font/README.md) | Checked-in `font0.tex` and `font1.tex` | Both are copied byte for byte to `EXP/FILES/`; the trial encoders use their fixed character map. |

The [shared mapping](tools/freaks/xs2_hangul.py) covers 2,350 KS X 1001 Hangul syllables. Check unsupported syllables and isolated jamo rather than substituting unrelated glyphs. A different TTF cannot expand the game's code table.

### Episode II trial

The trial is a separate program. [EXP assembly](tools/freaks/exp_scripts.py) uses this disc's scripts and executable, not an Episode II retail executable. Paths in the right column are relative to **`rebuilt/EXP/`**.

| Input under [text/EXP](text/EXP) | Editing rule | Output |
| --- | --- | --- |
| `sc*.txt`, `think*.txt` | Preserve [SB](tools/freaks/exp_sb.py) IDs and controls. Use literal `\n` where indicated. Check tutorial popups against their frames. | `FILES/yamamoto/*.sb`, `FILES/yamamoto/think/*.sb` and applicable `FILES/model/map/*.bin` |
| [MainMenu.txt](text/EXP/MainMenu.txt), [Tutorial.txt](text/EXP/Tutorial.txt) | [TXD](tools/freaks/exp_txd.py) limits are 10 KiB and 8 KiB respectively, including pointers. Keep `{SLOT}`; empty entries must point to a NUL. | `FILES/yosikawa/MainMenu.txd`, `FILES/yosikawa/Tutorial.txd` and matching slot code in `EXP.ELF` |
| `Citizen.txt`, `QuestMes.txt`, `Treasure.txt` | Edit quoted values only. The [field encoder](tools/freaks/exp_field.py) accounts for loader conversion, including spaces. Keep literal `\n` for in-game breaks and respect encoded field lengths. | Same filenames under `FILES/iwase/` |
| [batdat.txt](text/EXP/batdat.txt) | Keep hex IDs and tokens in [battle names, descriptions and messages](tools/freaks/exp_batdat.py). | `FILES/yamamoto/batdat.bin` |
| `s010310.txt`, `s010610.txt` | [Scripted captions](tools/freaks/exp_movie.py) retain timing, clears and setup. Use at most two lines with literal `\n`. The script buffer is 16 KiB; ruby has a restricted character set. | Corresponding `FILES/movie/` scripts, companion `t010700.txt` and executable allocation changes |
| [Executable.txt](text/EXP/Executable.txt) | Preserve tokens such as `{19:00}`, `{COUNT}` and `{CAMPAIGN}`. [Relocation](tools/freaks/exp_literal_relocation.py) is restricted to known space. Shorten fixed-slot strings if required. | `EXP.ELF` and its paired `OV02.OVL`; do not substitute OV01 |

[Runtime patches](tools/freaks/exp_runtime.py) handle spacing and positioning in selected menu, battle and pause fields. Keep padding, case, full-width punctuation and control sequences intentional. Compare numeric columns, cursor positions and the next screen as well as the edited label. Apply both fonts, the executable pair and all associated data from one build.

For [trial artwork](graphics/EXP), use grayscale for menu labels and location masks (white marks visible pixels on the location masks). Preserve RGBA on `titlefan`. The [trial graphics builder](tools/freaks/exp_graphics.py) writes members under `EXP/FILES/`, including `yosikawa/font.xtx` and `yosikawa/obj01.xtx`. These menu textures are distinct from the two text fonts.

### Optional ending video

The trial ending movie and the text script called `t010700.txt` are separate. To obtain an editing source, supply a directory containing the original **XENOSAGA.00, .01 and .02** chunks. The minimal preparation step does not create those full archives. The [extractor](tools/freaks/exp_ending_video.py) requires an unused destination inside the checkout.

```powershell
python -B tools/freaks/exp_ending_video.py "..\disc-files\EXP" "video/EXP/t010700.sfd"
ffmpeg -n -i video/EXP/t010700.sfd -map 0:v:0 -map 0:a:0 -c:v libx264 -crf 16 -c:a aac video/EXP/t010700_edit.mp4
```

1. Edit the working copy and export `video/EXP/t010700_KOR.mp4` with one video and one audio track aligned in time. Match the entire 512 × 448 stored frame.
2. For burned-in subtitles, supply the UTF-8 `t010700_KOR.srt` beside the MP4. Put `a_yeseo.ttf` and `BGREIRR.TTF` under `video/EXP/fonts/`. Vertical `[VERT]` cues use Windows Dotum. Do not burn in the same subtitles twice. An MP4 without an SRT needs no subtitle fonts.
3. Make FFmpeg and FFprobe available on PATH. Supply an [SFD_Muxer build](https://github.com/nebulas-astra/SFD_Muxer/tree/40a4fcbff24a30201464523816bb4470e03f3976) supporting `-M 1` as `.build-cache/tools/SFD_Muxer_V2.exe` or `SFD_Muxer.exe` on PATH. The builder does not install them.
4. Run the usual verify and rebuild commands. The replacement is `rebuilt/EXP/FILES/movie/t010700.sfd`. See the [subtitle renderer](tools/freaks/exp_ending_subtitles.py) for cue layout and glyph checks.

To return to the original movie, move both replacement inputs aside. Rebuilding removes an earlier generated SFD only if it matches the previous manifest. Restore the original movie separately in any external workspace where you already installed the replacement.

## Build outputs and reuse

The [pipeline](tools/freaks/rebuild_pipeline.py) compares input fingerprints and output hashes with the last successful build. Leave `rebuilt/`, `build.json` and `.build-cache/` together. Changed or missing outputs invalidate their unit. A shared tool change may invalidate several units.

| Unit | Examples of changes that trigger work |
| --- | --- |
| Shared | SCEN, database, launcher and ADV labels, shared font or GRP artwork |
| MINI | Puzzle boards, dictionary, MINI UI, sprites or MINI font |
| EXP text and runtime | Trial scripts, text fonts, captions, executable patches |
| EXP graphics | Trial menu or map artwork |
| EXP ending | Ending MP4, subtitle or encoding inputs |
| Save icon | Shared icon subtitle |

**Installing the result:** use a separate, complete disc workspace and a compatible repacker. Overlay each `build.json` output by relative path. Do not copy the JSON, cache or editor trees. Do not use a partial build after an error.

| Generated file | Example destination in a repacker's working tree |
| --- | --- |
| `rebuilt/SLPS_253.53` | `UNPACKED/SLPS_253.53` |
| `rebuilt/ADV/DAT00/SCEN00.DAT` | `UNPACKED/ADV/DAT00/SCEN00.DAT` |
| `rebuilt/EXP/EXP.ELF` | `UNPACKED/EXP/EXP.ELF` |
| `rebuilt/EXP/FILES/yosikawa/MainMenu.txd` | `UNPACKED/EXP/FILES/yosikawa/MainMenu.txd` |

The last row is an **archive member**. The external repacker must put it back into the trial archives. Merely adding a directory named `FILES` to an ISO will not do that. The root batch file neither copies files into another workspace nor authors a disc. Start from clean originals if a previous overlay contains files no longer in the manifest.

## Verification

**Without game data**, inspect the two command interfaces and run the preparation and reuse tests with temporary fixtures:

```powershell
python -B tools/rebuild_assets.py --help
python -B tools/freaks/exp_ending_video.py --help
python -B -m unittest tools.tests.test_prepare_originals tools.tests.test_rebuild_reuse
```

**With prepared originals**, run `.\Rebuild.bat --verify --no-pause` before publishing. The checks include encoded widths, link records, reconstructed graphics and selected game routines, such as [database rendering](tools/freaks/database_native.py) and [trial runtime behavior](tools/freaks/exp_runtime_native.py). These checks do not boot the disc.

**After rebuilding**, compare every published file with the manifest in PowerShell:

```powershell
$manifest = Get-Content -Raw -Encoding UTF8 .\build.json | ConvertFrom-Json
if (-not $manifest.outputs) { throw 'Empty output manifest' }
foreach ($entry in $manifest.outputs) {
    $file = Join-Path '.\rebuilt' $entry.path
    $hash = Get-FileHash -LiteralPath $file -Algorithm SHA256 -ErrorAction Stop
    if ($hash.Hash -ne $entry.sha256) { throw "Hash mismatch: $file" }
}
"Verified $($manifest.outputs.Count) files"
```

Finally, boot the repacked disc and use the [mode checklist](#project-status). Hashes establish which bytes were published, not whether the external repacker included them or whether a line is readable during play.

## Troubleshooting

| Symptom | First check |
| --- | --- |
| Missing module such as `capstone` | Run `python -m pip install -r tools/requirements.txt` with the same Python used by the batch file. |
| Original hash mismatch | Check the disc revision and restore the indicated baseline from a clean source. Do not replace expected hashes with those of edited files. |
| Width, buffer or slot error | Locate the reported ID. Reflow only where the format permits it; otherwise shorten the translation without changing tokens. Pixel and byte limits are independent. |
| Wrong glyphs or stale text | Compare the deployed font, executable and data hashes against one manifest. Check whether the text is actually part of a sprite. |
| Ending SRT requires an MP4 | Follow [the ending choice](#step-2-choose-the-trial-ending) before verification. |
| An edit appears to have been skipped | Check the exact input suffix and output path. Run full verification and rebuild, then check the external archive rather than editing generated files. |

## Acknowledgements

Thank you to the original *Xenosaga Freaks* team at Monolith Soft and Namco, and to the creators of *Mojipittan*, whose word puzzle inspired [Xenopittan](https://www.bandainamcoent.co.jp/cs/list/xenofreaks/xenopittan/index.html). For more about the collection, see [Namco's introduction](https://www.bandainamcoent.co.jp/corporate/bnours/nours/vol44/pdf/44_10_15.pdf#page=2) and the [contemporary Xenocomi feature](https://game.watch.impress.co.jp/docs/20040220/xenof.htm).

The [lexicon notes](tools/build_data/README.md) credit the National Institute of Korean Language dictionaries and document the source material used for the Korean puzzles.

Thank you to everyone who translated and proofread the scripts, redrew the interface, compared terminology across episodes, captured reference screens and played through the game to find mistakes that a file check could not catch.
