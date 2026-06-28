"""Whole-take comp (v0). Ranks vocal takes by usability and promotes one to the
comp lead. Segment-level comping (best phrase per line) is a later upgrade and
needs pitch/timing tracking; this version selects whole takes only.
"""


def build_comp(tracks: list) -> dict:
    """tracks: list of dicts with keys name, role, score.
    Returns ranking + chosen comp lead filename (or None)."""
    leads = [t for t in tracks if t["role"] == "lead_vocal"]
    takes = [t for t in tracks if t["role"] == "vocal_take"]

    pool = leads if leads else takes
    pool_sorted = sorted(pool, key=lambda t: t["score"], reverse=True)

    chosen = pool_sorted[0]["name"] if pool_sorted else None
    source = "lead_vocal" if leads else ("vocal_take" if takes else "none")

    ranking = [
        {
            "rank": i + 1,
            "name": t["name"],
            "score": t["score"],
            "flags": t["flags"],
            "chosen_lead": (t["name"] == chosen),
        }
        for i, t in enumerate(pool_sorted)
    ]
    return {
        "comp_lead": chosen,
        "comp_lead_source": source,
        "ranking": ranking,
        "note": ("Ranked by technical cleanliness, not performance. "
                 "Audition the top few and set your real lead in the UI."),
    }
