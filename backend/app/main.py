from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.geometry.engine import GeometryEngine, GeometryError
from app.llm.client import LLMClient, LLMConfigurationError, LLMOutputError, LLMRequestError
from app.schemas import BuildRequest, ChatRequest, ExportRequest, ExperimentRequest, ModelDocument, SettingsSaveRequest, SettingsTestRequest
from app.services.commands import ClarificationRequired, ModelCommandError, apply_instruction
from app.services.demo import demo_block_with_hole, parse_demo_message
from app.services.examples import all_examples
from app.services.experiments import run_mesh_experiment, save_experiment
from app.services.state import ModelStateStore
from app.services.secure_store import CredentialStoreError, delete_api_key, set_api_key
from app.services.settings import public_status, test_connection


app = FastAPI(title="ChatCAD API", version="0.2.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_methods=["*"], allow_headers=["*"])
engine = GeometryEngine()
state_path = Path(__file__).resolve().parents[1] / "data" / "project.json"
store = ModelStateStore(state_path, demo_block_with_hole())
LOCAL_ORIGINS = {"http://localhost:5173", "http://127.0.0.1:5173"}


def require_local_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin not in LOCAL_ORIGINS:
        raise HTTPException(status_code=403, detail="配置接口只允许本机 ChatCAD 页面访问")


def result_for(document: ModelDocument, tolerance: float, angular_tolerance: float = 0.5, mode: str = "local-demo") -> dict:
    shape, trace = engine.build_with_trace(document)
    result = engine.mesh(shape, tolerance, angular_tolerance)
    result["model"] = document.model_dump()
    result["trace"] = trace
    result["mode"] = mode
    return result


def current_mode() -> str:
    try:
        return LLMClient().effective_mode
    except LLMConfigurationError:
        return "configuration-error"


@app.get("/api/health")
def health() -> dict:
    settings = public_status()
    return {"status": "ok", "engine": "CadQuery/OpenCascade", "llm_mode": current_mode(), "llm_configured": settings["configured"]}


@app.get("/api/settings/status")
def settings_status(request: Request) -> dict:
    require_local_origin(request)
    return public_status()


@app.post("/api/settings/save")
def settings_save(request: Request, payload: SettingsSaveRequest) -> dict:
    require_local_origin(request)
    try:
        set_api_key(payload.api_key)
    except CredentialStoreError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {**public_status(), "message": "API Key 已保存到 Windows Credential Manager"}


@app.post("/api/settings/test")
def settings_test(request: Request, payload: SettingsTestRequest) -> dict:
    require_local_origin(request)
    return test_connection(payload.api_key)


@app.delete("/api/settings/key")
def settings_delete(request: Request) -> dict:
    require_local_origin(request)
    try:
        delete_api_key()
    except CredentialStoreError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {**public_status(), "message": "API Key 已从 Windows Credential Manager 删除"}


@app.get("/api/model/current")
def get_current() -> dict:
    try:
        with store.lock:
            return result_for(store.current, 0.5, mode=current_mode())
    except GeometryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/model/trace")
def get_trace(include_mesh: bool = False) -> dict:
    try:
        with store.lock:
            _, trace = engine.build_with_trace(store.current, include_mesh=include_mesh)
            return {"model_name": store.current.name, "trace": trace}
    except GeometryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/model/build")
def build(request: BuildRequest) -> dict:
    try:
        with store.lock:
            result = result_for(request.model, request.tolerance, mode=current_mode())
            store.commit(request.model)
    except GeometryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result


@app.post("/api/chat")
def chat(request: ChatRequest) -> dict:
    llm = LLMClient()
    try:
        with store.lock:
            mode = llm.effective_mode
            store.record_message("user", request.message)
            if mode == "llm":
                payload = llm.structured_instruction(request.message, store.current.model_dump(), store.conversation)
                candidate, assistant_message = apply_instruction(store.current, payload)
            else:
                candidate = parse_demo_message(request.message, store.current)
                assistant_message = "本地演示模式已解析指令并重建参数化模型。配置 LLM_MODE=llm 后可切换真实模型规划。"
            result = result_for(candidate, request.tolerance, request.angular_tolerance, mode=mode)
            store.commit(candidate)
            store.record_message("assistant", assistant_message)
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except LLMRequestError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except (LLMOutputError, ModelCommandError, ClarificationRequired, GeometryError) as exc:
        status = 409 if isinstance(exc, ClarificationRequired) else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc
    result["assistant_message"] = assistant_message
    result["prompt_mode"] = mode
    if mode == "llm" and llm.last_usage:
        result["llm_usage"] = llm.last_usage
    return result


@app.post("/api/model/undo")
def undo() -> dict:
    try:
        with store.lock:
            return result_for(store.undo(), 0.5, mode=current_mode())
    except GeometryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/model/redo")
def redo() -> dict:
    try:
        with store.lock:
            return result_for(store.redo(), 0.5, mode=current_mode())
    except GeometryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/model/export")
def export_model(request: ExportRequest):
    try:
        path = engine.export(request.model, request.format, request.tolerance)
    except GeometryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    media = {"json": "application/json", "step": "application/step", "stl": "model/stl"}[request.format]
    return FileResponse(path, media_type=media, filename=path.name)


@app.get("/api/examples")
def examples() -> dict:
    return {name: model.model_dump() for name, model in all_examples().items()}


@app.get("/api/examples/{name}")
def example(name: str) -> dict:
    model = all_examples().get(name)
    if model is None:
        raise HTTPException(status_code=404, detail=f"不存在的案例: {name}")
    try:
        return result_for(model, 0.5, mode="example")
    except GeometryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/model/mesh-experiment")
def mesh_experiment(request: ExperimentRequest) -> dict:
    if any(tolerance <= 0 for tolerance in request.tolerances):
        raise HTTPException(status_code=422, detail="所有网格容差必须大于 0")
    data = run_mesh_experiment(engine, request.model, request.tolerances, request.angular_tolerance)
    json_path, csv_path = save_experiment(data, state_path.parent)
    data["json_path"] = str(json_path)
    data["csv_path"] = str(csv_path)
    return data
