# ANAR Sound

**English** · [Türkçe](README.tr.md)

A free, open-source Windows program that splits songs into vocals, drums, bass and other parts, and changes their tempo and key. It can work offline and runs on your graphics card.

![ANAR Sound](docs/main.png)

Project owner: **ANAR** · License: **GPL-3.0-or-later** (see `LICENSE` and `THIRD_PARTY_NOTICES.md`)

## Install

**With the setup program (recommended):** download `ANAR-Sound-Setup-x.y.z.exe` from the [Releases](https://github.com/siranar/anar-sound/releases) page and run it.

- The setup asks for a language first (Türkçe, English, Deutsch, Español, Français).
- You choose which tools to install: beat detection, vocal tools, lyrics, downloading the models now, a desktop shortcut.
- Python, the right PyTorch for your graphics card and all packages are downloaded automatically (4–8 GB depending on your choice). No administrator rights are needed; the program goes to `%LOCALAPPDATA%\Programs\ANAR Sound`.
- Tools you skip can be installed later inside the program: **Tool Panel** > tool > **Install**.
- To remove it: Windows Settings > Apps > ANAR Sound > Uninstall.

An NVIDIA graphics card is strongly recommended. Without one, separation runs on the CPU and one song can take a very long time.

**From source:** clone the repository, run `install.bat` (installs Python 3.12 and the packages), then start the program with `run.bat`.

**Building the setup program:** put [uv](https://github.com/astral-sh/uv/releases)'s `uv.exe` in `tools\`, then run `makensis installer\ANARSound.nsi` (NSIS 3). The result is written to `dist\`.

If something goes wrong: `logs\crash.log` and `logs\app.log` in the program folder.

## Separation

Separation always runs at the highest quality, in two steps:

1. **BS-RoFormer** splits the song into vocals and instrumental. It is one of the open models with the least instrument bleed in the vocal.
2. **HT-Demucs (fine-tuned)** splits the instrumental into drums, bass and other (plus guitar and piano if you choose 6 parts). A bleed suppressor model then removes vocal leftovers from the Other channel.

Beats and tempo are found with **Beat This!**, the key with librosa. The models (about 1 GB) are downloaded once on the first separation. Adding the same song again does not separate it again.

## Use

- **Add song**, or drag a file onto the window, then choose how many parts: 4, 6, or the parts you want. Later the **+** button next to a song adds parts or switches from 4 to 6. Supported: MP3, WAV, FLAC, M4A, AAC, OGG, OPUS, WMA, AIFF, and the audio of video files such as MP4, MOV, MKV.
- **Channels:** M (mute), S (solo), pan knob, volume. Click a dB value to type a new one; the notch in the middle of the fader is 0 dB, far right is +12 dB, double-click returns to 0 dB. Drag the pan knob, double-click to centre. Right-click a channel to export just that channel.
- **Timeline:** click the ruler or a waveform to jump there. Ctrl + wheel zooms, Shift + wheel scrolls. The zoom buttons in the top bar and Ctrl +, Ctrl -, Ctrl 0 work too.
- **Tempo and key:** click the Tempo, Key or Start value above a song, enter the new value and press **Apply**. In the tempo window you can correct the detected tempo (÷ 2, × 2) or match another song. Only audible channels are processed; a channel you unmute later is processed at that moment. A running task can be stopped with **Cancel** next to its status.
- **Quality / Performance** (top bar, ⓘ explains them):
  - Quality: the best sound while listening too (Rubber Band R3). Takes longer.
  - Performance: a fast engine while listening (Signalsmith Stretch) with a very small difference. Exports are always processed again with Rubber Band R3.
- **Language:** the language code at the right end of the top bar (TR, EN, …). The new language takes effect after a restart.
- **Theme:** Tool Panel > Appearance > Dark theme. The program opens in the light theme.
- **Shortcuts:** Space play/pause, Home back to start, Ctrl+S save, Ctrl+O open.

![Zoomed in, dark theme](docs/zoom-dark.png)

## Tool Panel

Each feature in the list on the left is turned on or off with one switch; the right side explains what it does and what to watch for.

| Tool | What it does |
|---|---|
| Recover missed vocals | A second vocal pass on the instrumental adds vocal pieces the first pass missed |
| De-reverb | Reduces reverb and room echo on the vocal (Mel-Band RoFormer De-Reverb) |
| Vocal clean-up | Cleans noise and leftovers from the vocal (Mel-Band RoFormer Denoise) |
| Lead / backing vocal split | Splits the vocal into lead and backing vocal channels (Mel-Band RoFormer Karaoke) |
| Lyrics | Writes the lyrics, shows the current line while playing, saves .lrc / .txt (Whisper) |
| Metronome | Adds a click channel that sits on the beats |
| Beat lines | Beat and bar lines on the waveforms, bar numbers on the ruler |

![Tool Panel](docs/tool-panel.png)

## Export

The export buttons open a window: file name, format (WAV, FLAC, MP3), quality (32-bit float / 24-bit / 16-bit or 320 / 192 / 128 kbps), sample rate (44.1 / 48 kHz) and destination. The name is filled in for you, for example `Song name (vocal - 75BPM - Am)`.

## Folders

| Folder | Contents |
|---|---|
| `Documents\ANAR Sound\cache` | Separated stems and tool results |
| `Documents\ANAR Sound\models` | Downloaded models |
| `Documents\ANAR Sound\Exports` | Default export location |
| `Documents\ANAR Sound\Projects` | Project files |

The full list of the people and projects behind ANAR Sound is in the program under **Project > Credits**.

The screenshots use generated test audio.
