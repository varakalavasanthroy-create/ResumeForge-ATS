"""Loopback-only, text-only workbench with no external services."""

import tempfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .optimizer import Config, metrics, optimize

app = FastAPI(title="ResumeForge ATS")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


class Inputs(BaseModel):
    resume: str = Field(min_length=1, max_length=100000)
    jd: str = Field(min_length=1, max_length=50000)
    evidence: list[dict[str, Any]] = Field(default_factory=list, max_length=100)
    config: dict[str, float | int | str] = Field(default_factory=dict)


@app.middleware("http")
async def local_requests(request: Request, call_next):
    from starlette.responses import PlainTextResponse

    if request.method == "POST":
        if request.headers.get("origin") not in (
            None,
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ):
            return PlainTextResponse("Foreign origin", status_code=403)
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > 300000:
            return PlainTextResponse("Request body limit", status_code=413)
    return await call_next(request)


@app.post("/analyze")
def analyze(data: Inputs):
    return metrics(data.resume, data.jd)


@app.post("/optimize")
def run(data: Inputs):
    try:
        with tempfile.TemporaryDirectory() as directory:
            return optimize(
                data.resume,
                data.jd,
                data.evidence,
                Config(**data.config),
                Path(directory) / "state.sqlite",
            )
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(422, "Invalid evidence or optimizer configuration") from exc


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>ResumeForge ATS</title><style>body{font:17px system-ui;color:#183128;background:#f5f7f3;max-width:900px;margin:5vh auto;padding:20px}
label{display:block;font-weight:600;margin:1em 0}textarea{display:block;width:96%;padding:12px;font:16px system-ui}
button{background:#185540;color:white;border:0;border-radius:5px;padding:12px 20px;cursor:pointer}
pre{white-space:pre-wrap;overflow-wrap:anywhere}small{color:#42574c}</style><h1>ResumeForge ATS</h1>
<small>Local evidence workbench · Internal requirement coverage</small>
<label>Resume text<textarea id=r rows=5></textarea></label><label>Full job description<textarea id=j rows=4></textarea></label>
<label>Evidence records (JSON)<textarea id=e rows=3>[]</textarea></label>
<label>Search settings (JSON)<textarea id=c rows=2>{}</textarea></label>
<button onclick="run('analyze')">Analyze requirements</button> <button onclick="run('optimize')">Optimize resume</button>
<h2>Results</h2><pre id=o aria-live=polite></pre><script>
async function run(mode){try{o.textContent='Working…';let res=await fetch('/'+mode,{method:'POST',
headers:{'Content-Type':'application/json'},body:JSON.stringify({resume:r.value,jd:j.value,evidence:JSON.parse(e.value),config:JSON.parse(c.value)})});
let v=await res.json();o.textContent=JSON.stringify(v,null,2)}catch(error){o.textContent=error.message}}</script>"""
