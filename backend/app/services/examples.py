from __future__ import annotations

import math

from app.schemas import ModelDocument, Operation
from app.services.demo import demo_table


def mechanical_base() -> ModelDocument:
    operations = [Operation(id="base", type="box", parameters={"length": 160, "width": 100, "height": 12})]
    previous = "base"
    for index, (x, y) in enumerate([(-60, -35), (60, -35), (60, 35), (-60, 35)], 1):
        tool = f"mount_tool_{index}"
        result = f"mount_hole_{index}"
        operations.extend([
            Operation(id=tool, type="cylinder", parameters={"radius": 6, "height": 20}),
            Operation(id=f"{tool}_placed", type="translate", parameters={"x": x, "y": y, "z": 0}, inputs=[tool]),
            Operation(id=result, type="subtract", inputs=[previous, f"{tool}_placed"]),
        ])
        previous = result
    return ModelDocument(name="四孔机械底板", operations=operations, outputs=[previous], metadata={"kind": "mechanical_base", "dimensions": "160x100x12", "holes": 4})


def rounded_housing() -> ModelDocument:
    operations = [
        Operation(id="housing_blank", type="box", parameters={"length": 100, "width": 80, "height": 50}),
        Operation(id="housing_round", type="fillet", parameters={"radius": 6, "selector": "all"}, inputs=["housing_blank"]),
    ]
    return ModelDocument(name="圆角机械外壳", operations=operations, outputs=["housing_round"], metadata={"kind": "rounded_housing", "radius": 6})


def flange() -> ModelDocument:
    operations = [Operation(id="flange_blank", type="cylinder", parameters={"radius": 50, "height": 12})]
    previous = "flange_blank"
    holes = [(0, 0, 10)] + [(30 * math.cos(math.radians(angle)), 30 * math.sin(math.radians(angle)), 4) for angle in (0, 90, 180, 270)]
    for index, (x, y, radius) in enumerate(holes, 1):
        result = f"flange_cut_{index}"
        operations.append(Operation(id=result, type="hole", parameters={"radius": radius, "x": x, "y": y, "through": True}, inputs=[previous]))
        previous = result
    return ModelDocument(name="五孔法兰盘", operations=operations, outputs=[previous], metadata={"kind": "flange", "outer_diameter": 100, "thickness": 12})


def l_bracket() -> ModelDocument:
    operations = [
        Operation(id="horizontal", type="box", parameters={"length": 120, "width": 30, "height": 10}),
        Operation(id="vertical_blank", type="box", parameters={"length": 10, "width": 30, "height": 80}),
        Operation(id="vertical", type="translate", parameters={"x": -55, "y": 0, "z": 45}, inputs=["vertical_blank"]),
        Operation(id="bracket_union", type="union", inputs=["horizontal", "vertical"]),
        Operation(id="bracket_hole", type="hole", parameters={"diameter": 12, "x": -50, "y": 0, "through": True}, inputs=["bracket_union"]),
    ]
    return ModelDocument(name="带通孔 L 形支架", operations=operations, outputs=["bracket_hole"], metadata={"kind": "l_bracket", "hole_diameter": 12})


def all_examples() -> dict[str, ModelDocument]:
    return {
        "mechanical_base": mechanical_base(),
        "rounded_housing": rounded_housing(),
        "flange": flange(),
        "l_bracket": l_bracket(),
        "four_leg_table": demo_table(),
    }
