from __future__ import annotations

import json
import math
import os
import tempfile
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import cadquery as cq

from app.schemas import ModelDocument, Operation


class GeometryError(ValueError):
    """A deterministic error in the parametric model description."""


def _positive(parameters: Dict[str, float], name: str) -> float:
    value = float(parameters.get(name, 0))
    if value <= 0:
        raise GeometryError(f"参数 {name} 必须大于 0")
    return value


def _vector(parameters: Dict[str, float], prefix: str = "") -> Tuple[float, float, float]:
    return (
        float(parameters.get(f"{prefix}x", 0)),
        float(parameters.get(f"{prefix}y", 0)),
        float(parameters.get(f"{prefix}z", 0)),
    )


class GeometryEngine:
    """Builds real OpenCascade solids from a small, validated CAD DSL.

    CAD coordinates use millimetres and a right-handed XYZ system. Primitive
    boxes and cylinders are centred on the XY origin and start at z=-h/2,
    which makes transforms predictable for the renderer and parameter editor.
    """

    def build(self, document: ModelDocument) -> cq.Shape:
        if not document.outputs:
            raise GeometryError("模型没有 outputs")
        by_id = {operation.id: operation for operation in document.operations}
        if len(by_id) != len(document.operations):
            raise GeometryError("存在重复的操作 ID")
        cache: Dict[str, cq.Shape] = {}
        visiting: set[str] = set()

        def resolve(operation_id: str) -> cq.Shape:
            if operation_id not in by_id:
                raise GeometryError(f"引用不存在的对象 ID: {operation_id}")
            if operation_id in visiting:
                raise GeometryError(f"检测到循环依赖: {operation_id}")
            if operation_id in cache:
                return cache[operation_id]
            visiting.add(operation_id)
            operation = by_id[operation_id]
            result = self._primitive(operation) if operation.type in {
                "box", "cylinder", "sphere", "cone"
            } else self._operation(operation, resolve)
            visiting.remove(operation_id)
            if not result.isValid():
                raise GeometryError(f"操作 {operation_id} 生成了无效实体")
            cache[operation_id] = result
            return result

        shapes = [resolve(output_id) for output_id in document.outputs]
        result = shapes[0]
        for shape in shapes[1:]:
            result = result.fuse(shape)
        if not result.isValid() or result.Volume() <= 0:
            raise GeometryError("输出实体为空或无效")
        return result

    def _primitive(self, operation: Operation) -> cq.Shape:
        p = operation.parameters
        if operation.type == "box":
            length = _positive(p, "length")
            width = _positive(p, "width")
            height = _positive(p, "height")
            return cq.Workplane("XY").box(length, width, height).val()
        if operation.type == "cylinder":
            radius = _positive(p, "radius")
            height = _positive(p, "height")
            return cq.Workplane("XY").cylinder(height, radius).val()
        if operation.type == "sphere":
            return cq.Workplane("XY").sphere(_positive(p, "radius")).val()
        if operation.type == "cone":
            radius = _positive(p, "radius")
            height = _positive(p, "height")
            top_radius = float(p.get("top_radius", 0))
            if top_radius < 0:
                raise GeometryError("参数 top_radius 不能小于 0")
            return cq.Workplane("XY").cone(height, radius, top_radius).val()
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
            return shape.rotate((0, 0, 0), axis, angle)
        if operation.type == "extrude":
            return shape.extrude(_positive(p, "height"))
        raise GeometryError(f"不支持的操作类型: {operation.type}")

    def mesh(self, shape: cq.Shape, tolerance: float) -> dict:
        # Read the exact OpenCascade bounds before tessellate. OCC may add a
        # small meshing envelope while caching triangulation data.
        bounding = shape.BoundingBox()
        vertices, triangles = shape.tessellate(tolerance, tolerance)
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
            "bounds": {"x": bounding.xlen, "y": bounding.ylen, "z": bounding.zlen},
            "volume": float(shape.Volume()),
            "valid": bool(shape.isValid()),
        }

    def export(self, document: ModelDocument, file_format: str, tolerance: float = 0.5) -> Path:
        shape = self.build(document)
        output_dir = Path(tempfile.mkdtemp(prefix="chatcad-"))
        path = output_dir / f"{document.name.replace(' ', '_')}.{file_format}"
        if file_format == "json":
            path.write_text(json.dumps(document.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
        elif file_format == "step":
            cq.exporters.export(cq.Workplane(obj=shape), str(path), cq.exporters.ExportTypes.STEP)
        elif file_format == "stl":
            cq.exporters.export(cq.Workplane(obj=shape), str(path), cq.exporters.ExportTypes.STL, tolerance=tolerance)
        else:
            raise GeometryError(f"不支持的导出格式: {file_format}")
        if not path.exists() or path.stat().st_size == 0:
            raise GeometryError("导出文件为空")
        return path
