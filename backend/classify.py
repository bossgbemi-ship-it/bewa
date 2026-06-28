"""Classify each stem into a role. Naming heuristics first (strong, reliable),
acoustic fallback second. Every decision carries a human-readable reason so the
user can see WHY and override it in the UI.

Honest limit: harmony vs ad-lib vs lead vs alt-take is only reliably separable
by filename. Acoustically we can separate INSTRUMENTAL from VOCAL well, and not
much finer than that. Unlabeled vocals default to 'vocal_take'.
"""
import re

ROLES = ["lead_vocal", "vocal_take", "harmony", "adlib", "instrumental", "exclude"]

# checked in priority order; substring match on a separator-cleaned filename
_KEYWORDS = [
    ("instrumental", ["instrumental", "beat", "inst", "backing", "karaoke",
                      "prod", "type beat", "music", "riddim"]),
    ("harmony",      ["harmon", "harm", "stack", "bgv", "choir", "octave",
                      "double", "background", "back vocal"]),
    ("adlib",        ["adlib", "ad lib", "chant", "shout"]),
    ("lead_vocal",   ["lead", "main vocal", "main vox", "master vocal",
                      "comp", "primary"]),
    ("vocal_take",   ["take", "recording", "record", "raw", "vox", "vocal",
                      "verse", "chorus", "hook", "rough", "new", "final", " tk"]),
]


def _clean(filename: str) -> str:
    base = re.sub(r"\.(wav|wave)$", "", filename.lower())
    base = re.sub(r"[^a-z0-9]+", " ", base)        # _,-,. etc -> space
    return f" {base} ".replace("  ", " ")


def _name_role(filename: str):
    s = _clean(filename)
    for role, kws in _KEYWORDS:
        for kw in kws:
            if kw in s:
                return role, f"filename match '{kw.strip()}'"
    return None, None


def _acoustic_role(metrics: dict):
    """Coarse vocal vs instrumental from spectral + silence shape."""
    low = metrics["low_freq_ratio"]
    sil = metrics["silence_ratio"]
    cent = metrics["centroid_hz"]
    if low > 0.30 and sil < 0.25:
        return "instrumental", (f"acoustic: heavy low-end (low-freq ratio "
                                f"{low:.2f}) + continuous (silence {sil:.2f})")
    return "vocal_take", (f"acoustic: vocal-range profile (centroid "
                          f"{cent:.0f} Hz, silence {sil:.2f}); defaulted to take")


def classify(filename: str, metrics: dict) -> dict:
    role, reason = _name_role(filename)
    if role is None:
        role, reason = _acoustic_role(metrics)
        source = "acoustic"
    else:
        source = "filename"
        ar, _ = _acoustic_role(metrics)
        if role != "instrumental" and ar == "instrumental":
            reason += " (note: acoustics look instrumental — verify)"
        if role == "instrumental" and ar == "vocal_take":
            reason += " (note: acoustics look vocal — verify)"
    return {"role": role, "role_source": source, "role_reason": reason}
