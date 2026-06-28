"""Bewa backend — AI audio-engineer assistant. Local, offline, WAV-only (v0).

Run:  uvicorn backend.main:app --host 127.0.0.1 --port 8000
Open: http://127.0.0.1:8000
"""
import json
import os
import uuid

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

from . import audio_io as aio
from . import analyze as az
from . import classify as cls
from . import comp as cmp
from . import mixer as mx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE = os.path.join(ROOT, "workspace")
FRONTEND = os.path.join(ROOT, "frontend", "index.html")
os.makedirs(WORKSPACE, exist_ok=True)

app = FastAPI(title="Bewa", version="0.1.0")


def _session_dir(sid: str) -> str:
    d = os.path.join(WORKSPACE, sid)
    if not os.path.isdir(d):
        raise HTTPException(404, "Unknown session")
    return d


@app.get("/", response_class=HTMLResponse)
def index():
    with open(FRONTEND) as f:
        return f.read()


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/analyze")
async def analyze_zip(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".zip"):
        raise HTTPException(400, "Upload a .zip of WAV stems")
    sid = uuid.uuid4().hex[:10]
    sdir = os.path.join(WORKSPACE, sid)
    uploads = os.path.join(sdir, "uploads")
    os.makedirs(uploads, exist_ok=True)

    paths = aio.extract_wavs(await file.read(), uploads)
    if not paths:
        raise HTTPException(400, "No WAV files found inside the ZIP")

    tracks = []
    for p in paths:
        name = os.path.basename(p)
        mono, sr, ch = aio.load_mono(p)
        a = az.analyze(mono, sr)
        c = cls.classify(name, a["metrics"])
        tracks.append({
            "name": name, "path": p, "channels": ch, "samplerate": sr,
            "duration_s": a["duration_s"], "score": a["score"],
            "flags": a["flags"], "metrics": a["metrics"],
            "suggestions": a["suggestions"], **c,
        })

    comp = cmp.build_comp(tracks)
    state = {"session": sid, "tracks": tracks, "comp": comp}
    with open(os.path.join(sdir, "analysis.json"), "w") as f:
        json.dump(state, f, indent=2)
    # strip absolute paths from the API response
    public = {**state, "tracks": [{k: v for k, v in t.items() if k != "path"} for t in tracks]}
    return public


class MixRequest(BaseModel):
    session: str
    roles: dict = {}  # filename -> role override


@app.post("/api/mix")
def mix_session(req: MixRequest):
    sdir = _session_dir(req.session)
    with open(os.path.join(sdir, "analysis.json")) as f:
        state = json.load(f)

    plan = []
    for t in state["tracks"]:
        role = req.roles.get(t["name"], t["role"])
        if role == "exclude":
            continue
        plan.append({"path": t["path"], "name": t["name"], "role": role})
        t["role"] = role  # reflect override in report

    mix_result = mx.mix(sdir, plan)
    if "error" in mix_result:
        raise HTTPException(400, mix_result["error"])

    # rebuild comp using the final roles so report stays consistent
    comp = cmp.build_comp([{"name": t["name"], "role": t["role"],
                            "score": t["score"], "flags": t["flags"]}
                           for t in state["tracks"]])
    report_payload = {"session": req.session, "tracks": state["tracks"],
                      "comp": comp, "mix": mix_result}
    mx.write_report(sdir, report_payload)

    return {
        "session": req.session,
        "mix": mix_result,
        "comp": comp,
        "downloads": {
            "master": f"/api/download/{req.session}/output/master.wav",
            "report": f"/api/download/{req.session}/output/report.txt",
            "report_json": f"/api/download/{req.session}/output/report.json",
            "stems": [f"/api/download/{req.session}/output/stems/{n}"
                      for n in mix_result["stem_files"]],
        },
    }


@app.get("/api/download/{sid}/{path:path}")
def download(sid: str, path: str):
    sdir = _session_dir(sid)
    full = os.path.normpath(os.path.join(sdir, path))
    if not full.startswith(os.path.abspath(sdir)) or not os.path.isfile(full):
        raise HTTPException(404, "File not found")
    return FileResponse(full, filename=os.path.basename(full))
