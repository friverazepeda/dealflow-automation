import os
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

load_dotenv()

PROJECT_DIR = Path(__file__).resolve().parent.parent
SECRET = os.environ.get("WEBHOOK_SECRET", "")
app = FastAPI()


def _auth(request: Request):
    if not SECRET:
        raise RuntimeError("WEBHOOK_SECRET is not set")
    if request.headers.get("Authorization") != f"Bearer {SECRET}":
        raise HTTPException(status_code=401, detail="Unauthorized")


def _run(*args: str, cwd: Path = PROJECT_DIR) -> dict:
    try:
        proc = subprocess.run(
            args,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=600,
        )
        output = proc.stdout.strip() or proc.stderr.strip() or "(no output)"
        return {"ok": proc.returncode == 0, "output": output}
    except subprocess.TimeoutExpired:
        return {"ok": False, "output": "Timed out after 10 minutes"}
    except Exception as e:
        return {"ok": False, "output": str(e)}


@app.post("/sync")
async def sync(request: Request):
    _auth(request)
    result = _run(sys.executable, "run_pipeline.py", "--sync")
    return JSONResponse(result)


@app.post("/classify")
async def classify(request: Request):
    _auth(request)
    result = _run(sys.executable, "run_pipeline.py", "--classify")
    return JSONResponse(result)


@app.get("/status")
async def status(request: Request):
    _auth(request)
    result = _run(sys.executable, "run_pipeline.py", "--status")
    return JSONResponse(result)


@app.post("/deploy")
async def deploy(request: Request):
    _auth(request)
    result = _run("git", "pull")
    return JSONResponse(result)
