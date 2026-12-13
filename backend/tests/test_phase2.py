from __future__ import annotations

import json
import math
from pathlib import Path

import cadquery as cq
import httpx
import pytest
from fastapi.testclient import TestClient

from app.geometry.engine import GeometryEngine, GeometryError
from app.llm.client import LLMClient, LLMOutputError, LLMRequestError
from app.main import app
from app.schemas import ModelDocument, Operation
from app.services.commands import ModelCommandError, apply_instruction
from app.services.demo import demo_block_with_hole, demo_table, parse_demo_message
from app.services.examples import all_examples
from app.services.state import ModelStateStore


@pytest.fixture()
def engine() -> GeometryEngine:
    return GeometryEngine()


def test_primitives_boolean_transform_and_cycle(engine: GeometryEngine):
    box = ModelDocument(operations=[Operation(id="box", type="box", parameters={"length": 10, "width": 20, "height": 30})], outputs=["box"])
    assert math.isclose(engine.build(box).Volume(), 6000, rel_tol=1e-6)
    translated = ModelDocument(operations=[Operation(id="box", type="box", parameters={"length": 10, "width": 20, "height": 30}), Operation(id="move", type="translate", parameters={"x": 25, "y": 0, "z": 0}, inputs=["box"])], outputs=["move"])
    bounds = engine.mesh(engine.build(translated), 0.5)["bounds"]
    assert bounds["x"] == pytest.approx(10)
    union = ModelDocument(operations=[Operation(id="a", type="box", parameters={"length": 10, "width": 10, "height": 10}), Operation(id="b", type="translate", parameters={"x": 5, "y": 0, "z": 0}, inputs=["a"]), Operation(id="u", type="union", inputs=["a", "b"])], outputs=["u"])
    difference = ModelDocument(operations=union.operations + [Operation(id="d", type="subtract", inputs=["u", "a"])], outputs=["d"])
    intersection = ModelDocument(operations=union.operations + [Operation(id="i", type="intersect", inputs=["u", "a"])], outputs=["i"])
    assert engine.build(union).Volume() > engine.build(a := ModelDocument(operations=union.operations[:1], outputs=["a"])).Volume()
    assert engine.build(difference).Volume() > 0
    assert engine.build(intersection).Volume() > 0
    empty = ModelDocument(operations=[Operation(id="a", type="box", parameters={"length": 10, "width": 10, "height": 10}), Operation(id="b", type="translate", parameters={"x": 100, "y": 0, "z": 0}, inputs=["a"]), Operation(id="i", type="intersect", inputs=["a", "b"])], outputs=["i"])
    with pytest.raises(GeometryError, match="空几何体"):
        engine.build(empty)
    cycle = ModelDocument(operations=[Operation(id="a", type="translate", parameters={"x": 1}, inputs=["b"]), Operation(id="b", type="translate", parameters={"x": 1}, inputs=["a"])], outputs=["a"])
    with pytest.raises(GeometryError, match="循环依赖"):
        engine.build(cycle)


def test_hole_blind_hole_fillet_chamfer_and_extrusion(engine: GeometryEngine):
    through = ModelDocument(operations=[Operation(id="base", type="box", parameters={"length": 40, "width": 30, "height": 10}), Operation(id="hole", type="hole", parameters={"diameter": 10, "through": True}, inputs=["base"])], outputs=["hole"])
    blind = ModelDocument(operations=[Operation(id="base", type="box", parameters={"length": 40, "width": 30, "height": 10}), Operation(id="hole", type="hole", parameters={"diameter": 10, "depth": 4, "through": False}, inputs=["base"])], outputs=["hole"])
    assert engine.build(through).Volume() < engine.build(blind).Volume()
    for operation_type, parameter in [("fillet", {"radius": 2, "selector": "all"}), ("chamfer", {"amount": 2, "selector": "all"})]:
        model = ModelDocument(operations=[Operation(id="base", type="box", parameters={"length": 40, "width": 30, "height": 10}), Operation(id="finish", type=operation_type, parameters=parameter, inputs=["base"])], outputs=["finish"])
        assert engine.build(model).isValid()
    sketch = ModelDocument(operations=[Operation(id="profile", type="sketch", parameters={"points": [[0, 0], [20, 0], [20, 10], [0, 10]]}), Operation(id="solid", type="extrude", parameters={"height": 5}, inputs=["profile"])], outputs=["solid"])
    assert engine.build(sketch).Volume() == pytest.approx(1000, rel=1e-5)
    bowtie = ModelDocument(operations=[Operation(id="profile", type="sketch", parameters={"points": [[0, 0], [20, 20], [0, 20], [20, 0]]})], outputs=["profile"])
    with pytest.raises(GeometryError, match="自相交"):
        engine.build(bowtie)
    outside_hole = ModelDocument(operations=[Operation(id="base", type="box", parameters={"length": 40, "width": 30, "height": 10}), Operation(id="hole", type="hole", parameters={"diameter": 100, "through": True}, inputs=["base"])], outputs=["hole"])
    with pytest.raises(GeometryError, match="完全位于"):
        engine.build(outside_hole)


def test_examples_are_real_valid_solids(engine: GeometryEngine):
    assert set(all_examples()) == {"mechanical_base", "rounded_housing", "flange", "l_bracket", "four_leg_table", "bearing", "shaft", "stairs", "intersection"}
    for model in all_examples().values():
        shape, trace = engine.build_with_trace(model)
        assert shape.isValid() and shape.Volume() > 0
        assert trace and all(item["status"] == "success" for item in trace)
    _, trace_with_mesh = engine.build_with_trace(demo_block_with_hole(), include_mesh=True)
    assert all("mesh" in item for item in trace_with_mesh)


def test_multiround_table_sequence_and_stable_ids(engine: GeometryEngine):
    model = None
    messages = [
        "生成直径1000毫米、高750毫米、桌面厚30毫米的四腿圆桌",
        "将桌面直径修改为1200毫米",
        "将桌子整体高度修改为800毫米",
        "把四条桌腿改成一根中央支撑柱",
        "在桌面中心添加一个直径50毫米的通孔",
    ]
    snapshots = []
    for message in messages:
        model = parse_demo_message(message, model)
        shape = engine.build(model)
        snapshots.append((model, shape.Volume(), engine.mesh(shape, 0.5)["bounds"]))
        assert shape.isValid()
    assert snapshots[0][0].metadata["diameter"] == 1000
    assert snapshots[1][0].metadata["diameter"] == 1200
    assert snapshots[2][0].metadata["height"] == 800
    assert snapshots[3][0].metadata["legs"] == 1
    assert snapshots[4][0].metadata["hole_diameter"] == 50
    assert "table_top" in {operation.id for operation in snapshots[4][0].operations}
    assert snapshots[4][2]["x"] == pytest.approx(1200)


def test_command_dependency_guard_and_state_roundtrip(tmp_path: Path):
    current = demo_block_with_hole()
    with pytest.raises(ModelCommandError, match="仍被"):
        apply_instruction(current, {"action": "remove_operation", "operation_id": "base"})
    store = ModelStateStore(tmp_path / "project.json", current)
    table = demo_table()
    store.commit(table)
    store.commit(demo_table(1200))
    assert store.undo().metadata["diameter"] == 1000
    assert store.redo().metadata["diameter"] == 1200
    reloaded = ModelStateStore(tmp_path / "project.json", current)
    assert reloaded.current.metadata["diameter"] == 1200
    assert json.loads((tmp_path / "project.json").read_text(encoding="utf-8"))["metadata"]["diameter"] == 1200


def test_export_name_is_sanitized(tmp_path: Path):
    from app.geometry.engine import GeometryEngine
    model = demo_block_with_hole().model_copy(update={"name": "..\\..\\unsafe/name"})
    path = GeometryEngine().export(model, "json")
    assert path.parent.name.startswith("chatcad-")
    assert ".." not in path.name and "\\" not in path.name and "/" not in path.name


def test_llm_modes_and_invalid_output(monkeypatch):
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.setenv("LLM_MODE", "auto")
    assert LLMClient().effective_mode == "local-demo"
    monkeypatch.setenv("LLM_MODE", "llm")
    with pytest.raises(Exception, match="配置缺失"):
        LLMClient().effective_mode
    monkeypatch.setenv("LLM_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setenv("LLM_MODEL", "mock")
    response = httpx.Response(200, json={"choices": [{"message": {"content": "not-json"}}]}, request=httpx.Request("POST", "https://example.test"))
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: response)
    with pytest.raises(LLMOutputError):
        LLMClient().structured_instruction("创建盒子", None, [])


def test_llm_retry_and_network_error(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "llm")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setenv("LLM_MODEL", "mock")
    payloads = ["bad-json", json.dumps({"action": "clarify", "question": "需要尺寸"})]
    def fake_post(*args, **kwargs):
        content = payloads.pop(0)
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]}, request=httpx.Request("POST", "https://example.test"))
    monkeypatch.setattr(httpx, "post", fake_post)
    assert LLMClient().structured_instruction("创建盒子", None, [])["action"] == "clarify"
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: (_ for _ in ()).throw(httpx.ConnectError("offline")))
    with pytest.raises(LLMRequestError):
        LLMClient().structured_instruction("创建盒子", None, [])


def test_api_llm_mock_and_state_protection(monkeypatch, tmp_path: Path):
    import app.main as main
    main.store = ModelStateStore(tmp_path / "project.json", demo_block_with_hole())
    monkeypatch.setenv("LLM_MODE", "llm")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setenv("LLM_MODEL", "mock")
    model = demo_table().model_dump()
    response = httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"action": "replace_model", "model": model})}}]}, request=httpx.Request("POST", "https://example.test"))
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: response)
    client = TestClient(app)
    result = client.post("/api/chat", json={"message": "生成圆桌"})
    assert result.status_code == 200
    assert result.json()["mode"] == "llm"
    old_name = main.store.current.name
    bad = httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"action": "replace_model", "model": {"operations": [], "outputs": []}})}}]}, request=httpx.Request("POST", "https://example.test"))
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: bad)
    failed = client.post("/api/chat", json={"message": "生成坏模型"})
    assert failed.status_code == 422
    assert main.store.current.name == old_name


def test_mesh_experiment_api_writes_real_data(monkeypatch, tmp_path: Path):
    import app.main as main
    main.store = ModelStateStore(tmp_path / "project.json", demo_block_with_hole())
    monkeypatch.setenv("LLM_MODE", "local-demo")
    monkeypatch.setattr(main, "state_path", tmp_path / "project.json")
    result = TestClient(app).post("/api/model/mesh-experiment", json={"model": demo_block_with_hole().model_dump(), "tolerances": [0.1, 0.25, 0.5, 1, 2]}).json()
    assert len(result["rows"]) == 5
    assert all(row["triangle_count"] > 0 and row["stl_bytes"] > 100 for row in result["rows"])
    assert Path(result["json_path"]).exists() and Path(result["csv_path"]).exists()


@pytest.mark.parametrize("holes,height", [(6, 15), (8, 15), (8, 25)])
def test_flange_volume(engine, holes, height):
    from app.services.examples import flange
    document = flange(holes, height)
    expected = math.pi * (60**2 - 25**2 - holes * 4**2) * height
    meshes = [engine.mesh(engine.build(document), t, t) for t in (0.1, 2)]
    assert all(m["volume"] == pytest.approx(expected) for m in meshes)
    assert meshes[0]["triangle_count"] > meshes[1]["triangle_count"]


def test_preview_does_not_commit(monkeypatch, tmp_path):
    import app.main as main
    from app.services.examples import flange
    store = ModelStateStore(tmp_path / "project.json", demo_block_with_hole())
    monkeypatch.setattr(main, "store", store)
    client = TestClient(app)
    payload = {"model": flange().model_dump(), "tolerance": 2}
    coarse = client.post("/api/model/preview", json=payload).json()
    fine = client.post("/api/model/preview", json={"model": payload["model"]}).json()
    assert coarse["triangle_count"] < fine["triangle_count"]
    assert coarse["volume"] == pytest.approx(fine["volume"])
    assert store.version == 0 and len(store.history) == 1
    assert not store.state_path.exists()


def test_cone_center_and_volume(engine):
    op = Operation(id="tip", type="cone", parameters=dict(radius=10, height=30))
    shape = engine.build(ModelDocument(operations=[op], outputs=["tip"]))
    assert shape.Volume() == pytest.approx(math.pi * 1000)
    assert shape.BoundingBox().zmin == pytest.approx(-15)
    assert shape.BoundingBox().zmax == pytest.approx(15)
