from __future__ import annotations

import math
import re
from typing import Optional

from app.schemas import ModelDocument, Operation


def demo_table(
    diameter: float = 1000,
    height: float = 750,
    top_thickness: float = 30,
    legs: int = 4,
    hole_diameter: float | None = None,
) -> ModelDocument:
    if diameter <= 0 or height <= top_thickness or top_thickness <= 0:
        raise ValueError("圆桌尺寸必须满足 diameter > 0、height > top_thickness > 0")
    if legs not in {1, 4}:
        raise ValueError("演示圆桌只支持 1 根或 4 根支撑")
    leg_height = height - top_thickness
    top_radius = diameter / 2
    operations = [
        Operation(id="table_top", type="cylinder", parameters={"radius": top_radius, "height": top_thickness}),
    ]
    if legs == 1:
        operations.extend([
            Operation(id="leg_1", type="cylinder", parameters={"radius": 55, "height": leg_height}),
            Operation(id="leg_1_placed", type="translate", parameters={"x": 0, "y": 0, "z": -leg_height / 2 - top_thickness / 2}, inputs=["leg_1"]),
            Operation(id="table_result", type="union", inputs=["table_top", "leg_1_placed"]),
        ])
    else:
        for index in range(legs):
            angle = 360 * index / legs
            x = (top_radius - 85) * math.cos(math.radians(angle))
            y = (top_radius - 85) * math.sin(math.radians(angle))
            operations.extend([
                Operation(id=f"leg_{index + 1}", type="cylinder", parameters={"radius": 32, "height": leg_height}),
                Operation(id=f"leg_{index + 1}_placed", type="translate", parameters={"x": x, "y": y, "z": -leg_height / 2 - top_thickness / 2}, inputs=[f"leg_{index + 1}"]),
            ])
        previous = "table_top"
        for index in range(legs):
            operation_id = "table_result" if index == legs - 1 else f"join_{index + 1}"
            operations.append(Operation(id=operation_id, type="union", inputs=[previous, f"leg_{index + 1}_placed"]))
            previous = operation_id
    output_id = "table_result"
    if hole_diameter is not None:
        operations.append(Operation(id="table_hole", type="hole", parameters={"diameter": hole_diameter, "through": True, "z": 0}, inputs=[output_id]))
        output_id = "table_hole"
    return ModelDocument(
        name="四腿圆桌" if legs > 1 else "中央支撑圆桌",
        operations=operations,
        outputs=[output_id],
        metadata={"kind": "table", "diameter": diameter, "height": height, "top_thickness": top_thickness, "legs": legs, "hole_diameter": hole_diameter},
    )


def demo_block_with_hole() -> ModelDocument:
    operations = [
        Operation(id="base", type="box", parameters={"length": 60, "width": 40, "height": 10}),
        Operation(id="hole_tool", type="cylinder", parameters={"radius": 10, "height": 10}),
        Operation(id="result", type="subtract", inputs=["base", "hole_tool"]),
    ]
    return ModelDocument(name="60x40x10 通孔样例", operations=operations, outputs=["result"], metadata={"kind": "block_hole"})


def parse_demo_message(message: str, current: Optional[ModelDocument]) -> ModelDocument:
    text = message.strip().lower()
    if "四腿圆桌" in text or ("圆桌" in text and current is None):
        return demo_table(_number(text, "直径", 1000), _number(text, "高", 750), _number(text, "厚度", 30), 4)
    if "中央支撑柱" in text or "一根中央" in text:
        base = current or demo_table()
        meta = base.metadata
        return demo_table(float(meta.get("diameter", 1000)), float(meta.get("height", 750)), float(meta.get("top_thickness", 30)), 1, _hole_from_meta(meta))
    if "长方体" in text:
        return demo_block_with_hole()
    if current and ("圆桌" in text or (current.metadata.get("kind") == "table" and ("桌子" in text or "桌面" in text or "通孔" in text))):
        meta = current.metadata
        diameter = float(meta.get("diameter", 1000))
        if not ("通孔" in text or "孔" in text):
            diameter = _number(text, "直径", diameter)
        height = _number(text, "高", float(meta.get("height", 750)))
        legs = int(_number(text, "腿", float(meta.get("legs", 4))))
        hole = _hole_from_meta(meta)
        if "通孔" in text or "孔" in text:
            hole = _number(text, "直径", hole or 50) if "孔" in text and "直径" in text else (hole or 50)
        return demo_table(diameter, height, float(meta.get("top_thickness", 30)), legs, hole)
    if "通孔" in text:
        return demo_block_with_hole()
    return current or demo_block_with_hole()


def _hole_from_meta(meta: dict) -> float | None:
    value = meta.get("hole_diameter")
    return float(value) if value else None


def _number(text: str, label: str, default: float) -> float:
    match = re.search(rf"{re.escape(label)}(?:度)?\s*(?:为|改为|修改为|=)?\s*(\d+(?:\.\d+)?)", text)
    return float(match.group(1)) if match else default
