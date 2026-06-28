"""Automatic mix engine (v0 simple). Level + constant-power pan + sum + master
guard. No real EQ/compression applied — those ship as text suggestions in the
report (see analyze.py). Original uploads are never modified.

Role placement:
  instrumental : bed, centered, -3 dB, kept stereo if stereo
  lead (comp)  : centered, peak-normalized to sit on top
  harmony      : panned L/R alternately, -6 dB
  adlib        : centered, -5 dB
  takes (alt)  : excluded from the mix (listed as alternates)
"""
import os

import numpy as np

from . import audio_io as aio

TARGET_PEAK_DB = -1.0
MIX_SR = 44100

ROLE_GAIN_DB = {"instrumental": -3.0, "lead_vocal": 0.0, "harmony": -6.0, "adlib": -5.0}


def _to_stereo(data, pan):
    """data: [n] mono or [n, ch]. Returns [n, 2]. Mono is panned constant-power;
    stereo is passed through (pan ignored)."""
    if data.ndim == 2 and data.shape[1] >= 2:
        return data[:, :2]
    mono = data[:, 0] if data.ndim == 2 else data
    theta = (pan + 1.0) * 0.25 * np.pi
    return np.stack([np.cos(theta) * mono, np.sin(theta) * mono], axis=1)


def _peak_norm(data, target_db):
    peak = float(np.max(np.abs(data))) if data.size else 0.0
    if peak < 1e-9:
        return data
    return data * (aio.db_to_lin(target_db) / peak)


def mix(session_dir: str, plan: list) -> dict:
    """plan: list of dicts {path, name, role}. Returns mix report + output paths."""
    out_dir = os.path.join(session_dir, "output")
    stems_dir = os.path.join(out_dir, "stems")
    os.makedirs(stems_dir, exist_ok=True)

    used = [p for p in plan if p["role"] in ROLE_GAIN_DB]
    decisions = []
    rendered = []  # (stereo_array, name)
    harmony_i = 0

    for item in used:
        data, sr = aio.load_audio(item["path"])
        data = aio.resample_to(data, sr, MIX_SR)
        role = item["role"]

        if role == "harmony":
            pan = -0.6 if harmony_i % 2 == 0 else 0.6
            harmony_i += 1
        else:
            pan = 0.0

        # lead sits on top: peak-normalize then apply role gain
        if role == "lead_vocal":
            data = _peak_norm(data, -3.0)
        st = _to_stereo(data, pan)
        st = st * aio.db_to_lin(ROLE_GAIN_DB[role])

        rendered.append((st, item["name"]))
        # processed stem export (post level/pan, pre master normalize)
        aio.save_wav(os.path.join(stems_dir, item["name"]), st, MIX_SR)
        decisions.append({
            "name": item["name"], "role": role,
            "gain_db": ROLE_GAIN_DB[role],
            "pan": ("center" if pan == 0 else ("left" if pan < 0 else "right")),
        })

    if not rendered:
        return {"error": "Nothing to mix. Assign at least one stem a mix role."}

    length = max(st.shape[0] for st, _ in rendered)
    bus = np.zeros((length, 2), dtype=np.float64)
    for st, _ in rendered:
        bus[: st.shape[0]] += st

    pre_peak = float(np.max(np.abs(bus))) if bus.size else 0.0
    bus = _peak_norm(bus, TARGET_PEAK_DB)
    master_path = os.path.join(out_dir, "master.wav")
    aio.save_wav(master_path, bus, MIX_SR)

    return {
        "master": "output/master.wav",
        "stems_dir": "output/stems",
        "stem_files": [n for _, n in rendered],
        "decisions": decisions,
        "master_peak_before_db": round(aio.lin_to_db(pre_peak), 1),
        "master_peak_after_db": TARGET_PEAK_DB,
        "samplerate": MIX_SR,
        "duration_s": round(length / MIX_SR, 2),
    }


def write_report(session_dir: str, payload: dict):
    """Write report.json + a readable report.txt into output/."""
    import json

    out_dir = os.path.join(session_dir, "output")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "report.json"), "w") as f:
        json.dump(payload, f, indent=2)

    lines = ["BEWA MIX REPORT", "=" * 40, ""]
    lines.append("CLASSIFICATION")
    for t in payload.get("tracks", []):
        lines.append(f"  {t['name']:<28} -> {t['role']:<12} ({t['role_reason']})")
    lines.append("")
    comp = payload.get("comp", {})
    if comp:
        lines.append("VOCAL TAKE RANKING  (cleanliness, not performance)")
        for r in comp.get("ranking", []):
            star = "  <- comp lead" if r["chosen_lead"] else ""
            fl = ("; ".join(r["flags"]) or "clean")
            lines.append(f"  #{r['rank']} {r['name']:<24} {r['score']:>3}/100  [{fl}]{star}")
        lines.append("")
    mixr = payload.get("mix", {})
    if mixr and "decisions" in mixr:
        lines.append("MIX DECISIONS")
        for d in mixr["decisions"]:
            lines.append(f"  {d['name']:<28} {d['role']:<12} {d['gain_db']:+} dB  pan:{d['pan']}")
        lines.append(f"  master peak {mixr['master_peak_before_db']} -> {mixr['master_peak_after_db']} dBFS")
        lines.append("")
    lines.append("SUGGESTIONS (not applied — manual moves)")
    for t in payload.get("tracks", []):
        if t.get("suggestions"):
            lines.append(f"  {t['name']}:")
            for s in t["suggestions"]:
                lines.append(f"    - {s}")
    with open(os.path.join(out_dir, "report.txt"), "w") as f:
        f.write("\n".join(lines))
