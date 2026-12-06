from __future__ import annotations

import re
from copy import deepcopy
from typing import Optional

from app.schemas import ModelDocument, Operation


def demo_table(diameter: float = 1000, height: float = 750, top_thickness: float = 30, legs: int = 4) -> ModelDocument:
    leg_height = height - top_thickness
    leg_radius = 32
    top_radius = diameter / 2
    operations = [
        Operation(id="table_top", type="cylinder", parameters={"radius": top_radius, "height": top_thickness}),
    ]
    if legs == 1:
        operations.append(Operation(id="leg_1", type="cylinder", parameters={"radius": 55, "height": leg_height}))
        operations.append(Operation(id="leg_1_placed", type="translate", parameters={"x": 0, "y": 0, "z": -leg_height / 2 - top_thickness / 2}, inputs=["leg_1"]))
        operations.append(Operation(id="table_result", type="union", inputs=["table_top", "leg_1_placed"]))
    else:
        for index in range(legs):
            angle = 360 * index / legs
            import math
            x = (top_radius - 85) * math.cos(math.radians(angle))
            y = (top_radius - 85) * math.sin(math.radians(angle))
            operations.append(Operation(id=f"leg_{index + 1}", type="cylinder", parameters={"radius": leg_radius, "height": leg_height}))
            operations.append(Operation(id=f"leg_{index + 1}_placed", type="translate", parameters={"x": x, "y": y, "z": -leg_height / 2 - top_thickness / 2}, inputs=[f"leg_{index + 1}"]))
        previous = "table_top"
        for index in range(legs):
            operation_id = f"join_{index + 1}"
            operations.append(Operation(id=operation_id, type="union", inputs=[previous, f"leg_{index + 1}_placed"]))
            previous = operation_id
        operations.append(Operation(id="table_result", type="union", inputs=[previous, "table_top"]))
    return ModelDocument(name="四腿圆桌" if legs > 1 else "中央支撑圆桌", operations=operations, outputs=["table_result"], metadata={"kind": "table", "diameter": diameter, "height": height, "top_thickness": top_thickness, "legs": legs})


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
        diameter = _number(text, "直径", 1000)
        height = _number(text, "高", 750)
        thickness = _number(text, "厚度", 30)
        return demo_table(diameter, height, thickness, 4)
    if "中央支撑柱" in text or "一根中央" in text:
        base = current or demo_table()
        meta = base.metadata
        return demo_table(float(meta.get("diameter", 1000)), float(meta.get("height", 750)), float(meta.get("top_thickness", 30)), 1)
    if current and "圆桌" in text and ("修改" in text or "改成" in text or "直径" in text):
        diameter = _number(text, "直径", float(current.metadata.get("diameter", 1000)))
        legs = int(_number(text, "腿", float(current.metadata.get("legs", 4))))
        return demo_table(diameter, float(current.metadata.get("height", 750)), float(current.metadata.get("top_thickness", 30)), legs)
    if "长方体" in text or "通孔" in text:
        return demo_block_with_hole()
    return current or demo_block_with_hole()


def _number(text: str, label: str, default: float) -> float:
    match = re.search(rf"{re.escape(label)}\s*(?:为|改为|修改为|=)?\s*(\d+(?:\.\d+)?)", text)
    return float(match.group(1)) if match else default
