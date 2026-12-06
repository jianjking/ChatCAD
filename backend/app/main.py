from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.geometry.engine import GeometryEngine, GeometryError
from app.schemas import BuildRequest, ChatRequest, ExportRequest, ModelDocument
from app.services.demo import demo_block_with_hole, parse_demo_message


app = FastAPI(title="ChatCAD API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_methods=["*"], allow_headers=["*"])
engine = GeometryEngine()
state_path = Path(__file__).resolve().parents[1] / "data" / "project.json"
state_path.parent.mkdir(parents=True, exist_ok=True)
current_model: ModelDocument = demo_block_with_hole()
history: list[ModelDocument] = [current_model]
history_index = 0


def result_for(document: ModelDocument, tolerance: float) -> dict:
    shape = engine.build(document)
    result = engine.mesh(shape, tolerance)
    result["model"] = document.model_dump()
    result["mode"] = "local-demo"
    return result


def save_state(document: ModelDocument) -> None:
    state_path.write_text(json.dumps(document.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "engine": "CadQuery/OpenCascade", "llm_mode": "local-demo"}


@app.get("/api/model/current")
def get_current() -> dict:
    try:
        return result_for(current_model, 0.5)
    except GeometryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/model/build")
def build(request: BuildRequest) -> dict:
    global current_model, history, history_index
    try:
        result = result_for(request.model, request.tolerance)
    except GeometryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    current_model = request.model
    history = history[: history_index + 1] + [current_model]
    history_index = len(history) - 1
    save_state(current_model)
    return result


@app.post("/api/chat")
def chat(request: ChatRequest) -> dict:
    global current_model, history, history_index
    candidate = parse_demo_message(request.message, request.model or current_model)
    try:
        result = result_for(candidate, request.tolerance)
    except GeometryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    current_model = candidate
    history = history[: history_index + 1] + [current_model]
    history_index = len(history) - 1
    save_state(current_model)
    result["assistant_message"] = "本地演示模式已解析指令并重建参数化模型。你可以继续修改直径、腿数或支撑结构。"
    result["prompt_mode"] = "local-demo"
    return result


@app.post("/api/model/undo")
def undo() -> dict:
    global current_model, history_index
    if history_index == 0:
        return result_for(current_model, 0.5)
    history_index -= 1
    current_model = history[history_index]
    return result_for(current_model, 0.5)


@app.post("/api/model/redo")
def redo() -> dict:
    global current_model, history_index
    if history_index >= len(history) - 1:
        return result_for(current_model, 0.5)
    history_index += 1
    current_model = history[history_index]
    return result_for(current_model, 0.5)


@app.post("/api/model/export")
def export_model(request: ExportRequest):
    try:
        path = engine.export(request.model, request.format, request.tolerance)
    except GeometryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    media = {"json": "application/json", "step": "application/step", "stl": "model/stl"}[request.format]
    return FileResponse(path, media_type=media, filename=path.name)
