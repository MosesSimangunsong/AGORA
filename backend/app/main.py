"""Server backend AGORA.

Jalankan dari root repo:  npm run dev
atau khusus backend:      cd backend && uv run uvicorn app.main:app --reload --port 8000
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import config, simulation

app = FastAPI(title="AGORA Backend")
app.mount(
    "/prototypes/world-demo",
    StaticFiles(directory=config.ROOT_DIR / "prototypes" / "world-demo", html=True),
    name="world-demo",
)


@app.get("/demo", include_in_schema=False)
async def presentation():
    return RedirectResponse("/prototypes/world-demo/?replay=1&focus=turning-point")


@app.get("/examples/campus-motor-run.json", response_class=FileResponse)
async def demo_recording():
    return FileResponse(config.ROOT_DIR / "examples" / "campus-motor-run.json", media_type="application/json")


@app.get("/api/health")
async def health() -> dict:
    """Cek cepat bahwa backend hidup dan API key terbaca."""
    return {
        "status": "ok",
        "openai_key_loaded": bool(config.OPENAI_API_KEY),
        "openai_model": config.OPENAI_MODEL,
        "tavily_key_loaded": bool(config.TAVILY_API_KEY),
    }


@app.websocket("/ws/simulation")
async def simulation_socket(websocket: WebSocket) -> None:
    """Menerima skenario, lalu mengirim persona dan percakapan secara real-time."""
    await websocket.accept()
    try:
        message = await websocket.receive_json()
        scenario = str(message.get("scenario", "")).strip()
        if message.get("type") != "start" or not scenario:
            await websocket.send_json({"type": "error", "text": "Skenario kosong."})
            return
        await simulation.run(scenario, websocket.send_json)
    except WebSocketDisconnect:
        pass
