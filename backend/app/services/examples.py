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


def flange(count: int = 6, thickness: float = 15) -> ModelDocument:
    operations = [
        Operation(id="flange_body", type="cylinder", parameters={"radius": 60, "height": thickness}),
        Operation(id="center_hole", type="hole", parameters={"diameter": 50, "through": True}, inputs=["flange_body"]),
    ]
    for i in range(count):
        angle = math.tau * i / count
        operations.append(Operation(id=f"mount_hole_{i+1}", type="hole", inputs=[operations[-1].id],
                                    parameters={"diameter": 8, "through": True,
                                                "x": 45 * math.cos(angle), "y": 45 * math.sin(angle)}))
    return ModelDocument(name=f"法兰盘 · {count} 个安装孔", operations=operations,
                         outputs=[operations[-1].id], metadata={"kind": "flange"})


def l_bracket() -> ModelDocument:
    operations = [
        Operation(id="horizontal", type="box", parameters={"length": 120, "width": 30, "height": 10}),
        Operation(id="vertical_blank", type="box", parameters={"length": 10, "width": 30, "height": 80}),
        Operation(id="vertical", type="translate", parameters={"x": -55, "y": 0, "z": 45}, inputs=["vertical_blank"]),
        Operation(id="bracket_union", type="union", inputs=["horizontal", "vertical"]),
        Operation(id="bracket_hole", type="hole", parameters={"diameter": 12, "x": 40, "y": 0, "through": True}, inputs=["bracket_union"]),
    ]
    return ModelDocument(name="L 形安装支架", operations=operations, outputs=["bracket_hole"], metadata={"kind": "l_bracket", "hole_diameter": 12})


def bearing() -> ModelDocument:
    ops = [
        Operation(id="foot", type="box", parameters=dict(length=140, width=48, height=12)),
        Operation(id="mount_left", type="hole", inputs=["foot"], parameters=dict(x=-55, diameter=12)),
        Operation(id="mount_right", type="hole", inputs=["mount_left"], parameters=dict(x=55, diameter=12)),
        Operation(id="web", type="box", parameters=dict(length=70, width=28, height=42)),
        Operation(id="stand", type="translate", inputs=["web"], parameters=dict(z=26)),
        Operation(id="frame", type="union", inputs=["mount_right", "stand"]),
        Operation(id="boss", type="cylinder", parameters=dict(radius=36, height=40)),
        Operation(id="bore", type="cylinder", parameters=dict(radius=22, height=60)),
    ]
    for part in ("boss", "bore"):
        ops.extend([
            Operation(id=part+"_axis", type="rotate", inputs=[part], parameters=dict(axis_x=1, angle=90)),
            Operation(id=part+"_at", type="translate", inputs=[part+"_axis"], parameters=dict(z=46)),
        ])
    ops.extend([
        Operation(id="support", type="union", inputs=["frame", "boss_at"]),
        Operation(id="seat", type="subtract", inputs=["support", "bore_at"]),
    ])
    return ModelDocument(name="机械轴承座", operations=ops, outputs=["seat"])


def shaft() -> ModelDocument:
    ops = []
    z = -80
    for i, (r, h) in enumerate([(14, 30), (21, 35), (32, 18), (24, 45), (16, 32)]):
        ops.append(Operation(id=f"step_{i}", type="cylinder", parameters=dict(radius=r, height=h)))
        ops.append(Operation(id=f"at_{i}", type="translate", inputs=[f"step_{i}"], parameters=dict(z=z+h/2)))
        if i:
            ops.append(Operation(id=f"join_{i}", type="union", inputs=[ops[-3].id, f"at_{i}"]))
        z += h
    ops.append(Operation(id="shaft", type="rotate", inputs=[ops[-1].id], parameters=dict(axis_y=1, angle=90)))
    return ModelDocument(name="多级阶梯轴", operations=ops, outputs=["shaft"])


def stairs(steps: int = 15, rise: float = 16) -> ModelDocument:
    ops = [
        Operation(id="column", type="cylinder", parameters=dict(radius=11, height=steps*rise+20)),
        Operation(id="tread", type="box", parameters=dict(length=92, width=30, height=5)),
        Operation(id="corner", type="fillet", inputs=["tread"], parameters=dict(radius=4, selector="vertical")),
        Operation(id="post", type="cylinder", parameters=dict(radius=1.8, height=46)),
        Operation(id="rail", type="translate", inputs=["post"], parameters=dict(x=42, z=24)),
        Operation(id="unit", type="union", inputs=["corner", "rail"]),
    ]
    previous = "column"
    for i in range(steps):
        ops.extend([
            Operation(id=f"level_{i}", type="translate", inputs=["unit"],
                      parameters=dict(x=50, z=(i-steps/2)*rise)),
            Operation(id=f"turn_{i}", type="rotate", inputs=[f"level_{i}"], parameters=dict(axis_z=1, angle=i*27)),
            Operation(id=f"flight_{i}", type="union", inputs=[previous, f"turn_{i}"]),
        ])
        previous = ops[-1].id
    return ModelDocument(name="螺旋楼梯 · 15 级", operations=ops, outputs=[previous])


def intersection() -> ModelDocument:
    return ModelDocument(name="球与立方体交集", operations=[
        Operation(id="cube", type="box", parameters=dict(length=80, width=80, height=80)),
        Operation(id="ball", type="sphere", parameters=dict(radius=50)),
        Operation(id="common", type="intersect", inputs=["cube", "ball"]),
    ], outputs=["common"])


def all_examples() -> dict[str, ModelDocument]:
    return {
        "flange": flange(),
        "l_bracket": l_bracket(),
        "bearing": bearing(),
        "shaft": shaft(),
        "four_leg_table": demo_table(),
        "stairs": stairs(),
        "intersection": intersection(),
        "mechanical_base": mechanical_base(),
        "rounded_housing": rounded_housing(),
    }
