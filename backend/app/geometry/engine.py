from __future__ import annotations

import json
import math
import re
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

import cadquery as cq

from app.schemas import ModelDocument, Operation


class GeometryError(ValueError):
    """A deterministic error in the parametric model description."""


def _positive(parameters: Dict[str, Any], name: str) -> float:
    value = float(parameters.get(name, 0))
    if value <= 0:
        raise GeometryError(f"参数 {name} 必须大于 0")
    return value


def _vector(parameters: Dict[str, Any], prefix: str = "") -> Tuple[float, float, float]:
    values = (
        float(parameters.get(f"{prefix}x", 0)),
        float(parameters.get(f"{prefix}y", 0)),
        float(parameters.get(f"{prefix}z", 0)),
    )
    if any(abs(value) > 1_000_000 for value in values):
        raise GeometryError("坐标参数超出 1000000 mm 限制")
    return values


def _orientation(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a: tuple[float, float], b: tuple[float, float], point: tuple[float, float]) -> bool:
    return min(a[0], b[0]) <= point[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= point[1] <= max(a[1], b[1])


def _segments_intersect(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float], d: tuple[float, float]) -> bool:
    values = (_orientation(a, b, c), _orientation(a, b, d), _orientation(c, d, a), _orientation(c, d, b))
    epsilon = 1e-9
    if values[0] * values[1] < -epsilon and values[2] * values[3] < -epsilon:
        return True
    return any(abs(value) <= epsilon and _on_segment(first, second, point) for value, first, second, point in [
        (values[0], a, b, c), (values[1], a, b, d), (values[2], c, d, a), (values[3], c, d, b)
    ])


def _validate_polygon(points: list[tuple[float, float]]) -> None:
    if len(points) > 1000:
        raise GeometryError("sketch 点数不能超过 1000")
    if len(set(points)) != len(points):
        raise GeometryError("sketch 不能包含重复点")
    for index in range(len(points)):
        a = points[index]
        b = points[(index + 1) % len(points)]
        if a == b:
            raise GeometryError("sketch 不能包含重复相邻点")
        for other in range(index + 1, len(points)):
            c = points[other]
            d = points[(other + 1) % len(points)]
            if other in {index, (index - 1) % len(points), (index + 1) % len(points)}:
                continue
            if index == 0 and other == len(points) - 1:
                continue
            if _segments_intersect(a, b, c, d):
                raise GeometryError("sketch 存在自相交边")


def _bounds(shape: cq.Shape) -> dict[str, float]:
    bounding = shape.BoundingBox()
    return {"x": float(bounding.xlen), "y": float(bounding.ylen), "z": float(bounding.zlen)}


class GeometryEngine:
    """Build real OpenCascade shapes from the ChatCAD JSON DSL.

    Coordinates are millimetres in a right-handed XYZ system. Primitive boxes,
    cylinders, spheres and cones are centred on the local origin. The engine is
    deliberately whitelist-based and never evaluates model text as code.
    """

    primitive_types = {"box", "cylinder", "sphere", "cone", "sketch"}

    def build(self, document: ModelDocument) -> cq.Shape:
        shape, _ = self.build_with_trace(document)
        return shape

    def build_with_trace(self, document: ModelDocument, include_mesh: bool = False) -> tuple[cq.Shape, list[dict[str, Any]]]:
        if not document.outputs:
            raise GeometryError("模型没有 outputs")
        by_id = {operation.id: operation for operation in document.operations}
        if len(by_id) != len(document.operations):
            raise GeometryError("存在重复的操作 ID")
        cache: Dict[str, cq.Shape] = {}
        visiting: set[str] = set()
        trace: list[dict[str, Any]] = []

        def resolve(operation_id: str) -> cq.Shape:
            if operation_id not in by_id:
                raise GeometryError(f"引用不存在的对象 ID: {operation_id}")
            if operation_id in visiting:
                raise GeometryError(f"检测到循环依赖: {operation_id}")
            if operation_id in cache:
                return cache[operation_id]
            operation = by_id[operation_id]
            started = time.perf_counter()
            entry: dict[str, Any] = {
                "id": operation.id,
                "type": operation.type,
                "parameters": operation.parameters,
                "inputs": operation.inputs,
                "status": "running",
            }
            visiting.add(operation_id)
            try:
                if operation.type in self.primitive_types:
                    result = self._primitive(operation)
                else:
                    result = self._operation(operation, resolve)
                if not result.isValid():
                    raise GeometryError(f"操作 {operation_id} 生成了无效实体")
                if operation.type != "sketch" and result.Volume() <= 0:
                    raise GeometryError(f"操作 {operation_id} 生成了空几何体")
                cache[operation_id] = result
                entry.update({
                    "status": "success",
                    "volume": float(result.Volume()),
                    "bounds": _bounds(result),
                })
                if include_mesh:
                    entry["mesh"] = self.mesh(result, 0.25, 0.25)
                trace.append(entry)
                return result
            except Exception as exc:
                entry.update({"status": "error", "error": str(exc)})
                trace.append(entry)
                raise
            finally:
                visiting.discard(operation_id)
                entry["duration_ms"] = round((time.perf_counter() - started) * 1000, 3)

        shapes = [resolve(output_id) for output_id in document.outputs]
        result = shapes[0]
        for shape in shapes[1:]:
            result = result.fuse(shape)
        if not result.isValid() or result.Volume() <= 0:
            raise GeometryError("输出实体为空或无效")
        return result, trace

    def _primitive(self, operation: Operation) -> cq.Shape:
        p = operation.parameters
        if operation.type == "box":
            return cq.Workplane("XY").box(_positive(p, "length"), _positive(p, "width"), _positive(p, "height")).val()
        if operation.type == "cylinder":
            return cq.Workplane("XY").cylinder(_positive(p, "height"), _positive(p, "radius")).val()
        if operation.type == "sphere":
            return cq.Workplane("XY").sphere(_positive(p, "radius")).val()
        if operation.type == "cone":
            top_radius = float(p.get("top_radius", 0))
            if top_radius < 0:
                raise GeometryError("参数 top_radius 不能小于 0")
            height = _positive(p, "height")
            radius = _positive(p, "radius")
            if radius == top_radius:
                return cq.Workplane("XY").cylinder(height, radius).val()
            return cq.Solid.makeCone(radius, top_radius, height, (0, 0, -height / 2))
        if operation.type == "sketch":
            points = p.get("points")
            if not isinstance(points, list) or len(points) < 3:
                raise GeometryError("sketch 至少需要三个二维点")
            normalized: list[tuple[float, float]] = []
            for point in points:
                if not isinstance(point, list) or len(point) != 2:
                    raise GeometryError("sketch 的 points 必须是二维点数组")
                normalized.append((float(point[0]), float(point[1])))
            if normalized[0] == normalized[-1]:
                normalized.pop()
            if len(normalized) < 3:
                raise GeometryError("sketch 必须形成闭合多边形")
            _validate_polygon(normalized)
            wire = cq.Workplane("XY").polyline(normalized).close().val()
            face = cq.Face.makeFromWires(wire)
            if face.Area() <= 1e-9:
                raise GeometryError("sketch 面积必须大于 0")
            return face
        raise GeometryError(f"不支持的基础体类型: {operation.type}")

    def _operation(self, operation: Operation, resolve) -> cq.Shape:
        p = operation.parameters
        inputs = operation.inputs
        if operation.type in {"union", "subtract", "intersect"}:
            if len(inputs) != 2:
                raise GeometryError(f"{operation.type} 必须引用两个对象")
            left = resolve(inputs[0])
            right = resolve(inputs[1])
            try:
                if operation.type == "union":
                    return left.fuse(right)
                if operation.type == "subtract":
                    return left.cut(right)
                return left.intersect(right)
            except Exception as exc:
                raise GeometryError(f"布尔运算失败: {exc}") from exc
        if operation.type == "hole":
            if len(inputs) != 1:
                raise GeometryError("hole 必须引用一个目标实体")
            target = resolve(inputs[0])
            radius = float(p.get("radius", 0))
            if radius <= 0 and float(p.get("diameter", 0)) > 0:
                radius = float(p["diameter"]) / 2
            if radius <= 0:
                raise GeometryError("hole 的 radius 或 diameter 必须大于 0")
            box = target.BoundingBox()
            through = bool(p.get("through", True))
            depth = float(p.get("depth", box.zlen + 2))
            if not through and (depth <= 0 or depth > box.zlen + 1e-6):
                raise GeometryError("盲孔深度必须大于 0 且不超过目标高度")
            height = box.zlen + 2 if through else depth
            z = (box.zmin + box.zmax) / 2 if through else box.zmax - depth / 2
            x = float(p.get("x", 0))
            y = float(p.get("y", 0))
            if x - radius < box.xmin or x + radius > box.xmax or y - radius < box.ymin or y + radius > box.ymax:
                raise GeometryError("孔必须完全位于目标实体的 XY 包围盒内部")
            tool = cq.Workplane("XY").cylinder(height, radius).val().translate(cq.Vector(x, y, z))
            return target.cut(tool)
        if operation.type == "extrude":
            if len(inputs) != 1:
                raise GeometryError("extrude 必须引用一个 sketch")
            return cq.Workplane(obj=resolve(inputs[0])).extrude(_positive(p, "height")).val()
        if operation.type in {"chamfer", "fillet"}:
            if len(inputs) != 1:
                raise GeometryError(f"{operation.type} 必须引用一个实体")
            amount_name = "amount" if operation.type == "chamfer" else "radius"
            amount = _positive(p, amount_name)
            selected = self._select_edges(resolve(inputs[0]), str(p.get("selector", "all")))
            try:
                if operation.type == "chamfer":
                    return selected.chamfer(amount).val()
                return selected.fillet(amount).val()
            except Exception as exc:
                raise GeometryError(f"{operation.type} 执行失败：{exc}") from exc
        if len(inputs) != 1:
            raise GeometryError(f"{operation.type} 必须引用一个对象")
        shape = resolve(inputs[0])
        if operation.type == "translate":
            return shape.translate(cq.Vector(*_vector(p)))
        if operation.type == "rotate":
            axis = _vector(p, "axis_")
            if axis == (0, 0, 0):
                raise GeometryError("旋转轴不能为零向量")
            angle = float(p.get("angle", 0))
            if abs(angle) > 36000:
                raise GeometryError("旋转角度超出限制")
            return shape.rotate((0, 0, 0), axis, angle)
        raise GeometryError(f"不支持的操作类型: {operation.type}")

    def _select_edges(self, shape: cq.Shape, selector: str) -> cq.Workplane:
        workplane = cq.Workplane(obj=shape)
        if selector == "all":
            return workplane.edges()
        if selector == "vertical":
            return workplane.edges("|Z")
        if selector == "top":
            return workplane.edges(">Z")
        if selector == "bottom":
            return workplane.edges("<Z")
        raise GeometryError("边选择器只能是 all、vertical、top 或 bottom")

    def mesh(self, shape: cq.Shape, tolerance: float, angular_tolerance: float | None = None) -> dict:
        bounding = shape.BoundingBox()
        started = time.perf_counter()
        vertices, triangles = shape.tessellate(tolerance, angular_tolerance or tolerance)
        flat_vertices: List[float] = []
        for vertex in vertices:
            flat_vertices.extend([float(vertex.x), float(vertex.y), float(vertex.z)])
        indices: List[int] = []
        for triangle in triangles:
            indices.extend([int(triangle[0]), int(triangle[1]), int(triangle[2])])
        return {
            "vertices": flat_vertices,
            "indices": indices,
            "vertex_count": len(vertices),
            "triangle_count": len(triangles),
            "bounds": {"x": float(bounding.xlen), "y": float(bounding.ylen), "z": float(bounding.zlen)},
            "volume": float(shape.Volume()),
            "valid": bool(shape.isValid()),
            "mesh_time_ms": round((time.perf_counter() - started) * 1000, 3),
            "linear_tolerance": tolerance,
            "angular_tolerance": angular_tolerance or tolerance,
        }

    def export_shape(self, shape: cq.Shape, path: Path, file_format: str, tolerance: float = 0.5, angular_tolerance: float = 0.5) -> Path:
        if file_format == "json":
            raise GeometryError("json 导出需要 ModelDocument")
        export_type = cq.exporters.ExportTypes.STEP if file_format == "step" else cq.exporters.ExportTypes.STL
        if file_format not in {"step", "stl"}:
            raise GeometryError(f"不支持的导出格式: {file_format}")
        cq.exporters.export(cq.Workplane(obj=shape), str(path), export_type, tolerance=tolerance, angularTolerance=angular_tolerance)
        if not path.exists() or path.stat().st_size == 0:
            raise GeometryError("导出文件为空")
        return path

    def export(self, document: ModelDocument, file_format: str, tolerance: float = 0.5, angular_tolerance: float = 0.5) -> Path:
        shape = self.build(document)
        output_dir = Path(tempfile.mkdtemp(prefix="chatcad-"))
        safe_name = re.sub(r"[^\w\-.\u4e00-\u9fff]+", "_", document.name).strip("._") or "chatcad_model"
        path = output_dir / f"{safe_name}.{file_format}"
        if file_format == "json":
            path.write_text(json.dumps(document.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            self.export_shape(shape, path, file_format, tolerance, angular_tolerance)
        return path
