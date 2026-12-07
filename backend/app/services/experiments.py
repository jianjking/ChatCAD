from __future__ import annotations

import csv
import json
import time
from pathlib import Path

from app.geometry.engine import GeometryEngine
from app.schemas import ModelDocument


def run_mesh_experiment(engine: GeometryEngine, model: ModelDocument, tolerances: list[float], angular_tolerance: float) -> dict:
    rows: list[dict] = []
    for tolerance in tolerances:
        # Keep every row tied to the same exact model while varying both OCC
        # linear and angular tessellation controls. The default 0.5 scale
        # produces the five distinct pairs 0.1/0.1 through 2.0/2.0.
        row_angular_tolerance = max(0.05, min(30.0, angular_tolerance * (tolerance / 0.5)))
        started = time.perf_counter()
        shape = engine.build(model)
        mesh = engine.mesh(shape, tolerance, row_angular_tolerance)
        output = Path(engine.export(model, "stl", tolerance, row_angular_tolerance))
        rows.append({
            "linear_tolerance": tolerance,
            "angular_tolerance": row_angular_tolerance,
            "vertex_count": mesh["vertex_count"],
            "triangle_count": mesh["triangle_count"],
            "stl_bytes": output.stat().st_size,
            "mesh_time_ms": mesh["mesh_time_ms"],
            "total_time_ms": round((time.perf_counter() - started) * 1000, 3),
        })
    return {"model_name": model.name, "rows": rows}


def save_experiment(data: dict, output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "mesh_experiment_latest.json"
    csv_path = output_dir / "mesh_experiment_latest.csv"
    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
        rows = data.get("rows", [])
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()) if rows else ["linear_tolerance"])
        writer.writeheader()
        writer.writerows(rows)
    return json_path, csv_path
