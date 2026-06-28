# Bewa — AI mix engine (v0)

An AI audio-engineer assistant. Drop a ZIP of WAV stems → it classifies them,
triages your vocal takes by cleanliness, builds a rough mix, and exports a
master + processed stems + a report. Runs **locally and fully offline**. No
ffmpeg, no cloud, no APIs. WAV in, WAV out.

> Built by Joseph ♥

## Run it (60 seconds)

**Mac / Linux**
```bash
cd bewa
chmod +x run.sh
./run.sh
```

**Windows**
```bat
cd bewa
run.bat
```

Then open **http://127.0.0.1:8000**, drop a ZIP of WAVs, hit **Build mix**.

First launch creates a virtualenv and installs deps (~30s). After that it's instant.

Manual start if you prefer:
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

## What it does

1. **ZIP → stems.** Extracts every WAV, ignores junk (`__MACOSX`, hidden files).
2. **Classify.** Naming heuristics first, acoustic fallback (instrumental vs vocal).
   Every call shows *why*, and you can override the role per file in the UI.
3. **Triage takes.** Each vocal take gets a 0–100 **usability** score + flags
   (clipping, low level, noise, silence, short, DC offset).
4. **Comp.** Promotes the cleanest take to comp lead (whole takes, v0).
5. **Mix.** Levels + constant-power panning + master normalize to −1 dBFS.
   Lead centered, harmonies panned L/R, ad-libs lowered, instrumental as bed.
6. **Export.** `master.wav`, processed `stems/`, `report.txt` + `report.json`.

## Read this — what the score means

The score measures how **clean and usable** a take is. It does **not** hear
phrasing, pitch, emotion, or vibe. The cleanest take is rarely the best
performance. Use the triage to throw out broken takes, then **pick the
performance yourself** and set it as lead in the UI.

EQ and compression are **suggested** in the report, not applied. v0 keeps its
hands off your tone on purpose.

## Not in v0 (next upgrades)
- Segment-level comping (best phrase per line) — needs pitch/timing tracking
- Real applied EQ / compression / de-noise
- True "best performance" detection (pitch + timing)
- MP3/other formats (would add ffmpeg) · demucs stem separation · Tauri desktop wrap

## Stack
FastAPI + numpy + scipy + soundfile · vanilla-JS single-page UI. That's it.

## Layout
```
bewa/
  backend/  audio_io · analyze · classify · comp · mixer · main
  frontend/ index.html
  workspace/  (created at runtime: per-session uploads + output)
```

Originals are never modified. Each upload gets its own `workspace/<session>/`.
