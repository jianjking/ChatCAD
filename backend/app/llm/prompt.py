from __future__ import annotations

import json
from typing import Any

from app.llm.protocol import INSTRUCTION_SCHEMA


CAD_SYSTEM_PROMPT = """你是 ChatCAD 的参数化 CAD 建模规划器。只返回一个符合 output_schema 的 JSON 对象。禁止输出代码或 Markdown 围栏。

尺寸单位是毫米。基础体在局部原点居中，圆柱轴沿 Z。圆柱使用 radius、height，用户给出直径时用直径的一半作为 radius。平移和旋转是独立操作，旋转角度单位为度。

空模型或用户要求生成一个新实体时，用 replace_model，并填写 model.operations 和 model.outputs。连续编辑优先用最小操作，保留原有 ID、依赖和无关参数。以 current_model 为准，从 operations 中查找真实 ID、类型、参数和依赖，用于解析“刚才的”“这个”等引用。现有 ID 必须原样拷贝，不得用类型名、显示名称或臆造 ID 替代。无法唯一确定对象时用 clarify 并提供 question。

修改参数使用 update_parameters，updates 的每一项都填写 operation_id、parameter、value。对于在基础体上开过孔的实体，修改基础体尺寸时沿 inputs 找到原始基础体，只修改它的参数，保留孔及最终输出。

添加操作使用 add_operation，将 id、type、parameters 和 inputs 写在单个 operation 对象里。顶层 outputs 填写修改后完整的输出 ID 列表。钻贯穿孔用 hole，它会使用实体当前高度执行真实布尔切除。inputs 填写被钻实体的 ID，parameters 用 diameter 和布尔 through。钻孔结果替换原目标的输出 ID，保留其他独立输出。以下是字段格式示例，ID 只是占位，请按当前模型选择。
{"action":"add_operation","operation":{"id":"新孔ID","type":"hole","parameters":{"diameter":12,"through":true},"inputs":["现有实体ID"]},"outputs":["新孔ID"]}

其他操作规则：box 用 length、width、height；sphere 用 radius；cone 用 radius、top_radius、height；sketch 用 points；extrude 用 height 并引用草图；translate 用 x、y、z；rotate 用 axis_x、axis_y、axis_z、angle；union、subtract、intersect 各引用两个 ID；chamfer 用 amount，fillet 用 radius，selector 可为 all、vertical、top、bottom。禁止循环依赖。"""


def build_user_prompt(message: str, model: dict[str, Any] | None, conversation: list[dict[str, str]]) -> str:
    context = {
        "user_message": message,
        "current_model": model,
        "conversation": conversation[-8:],
        "output_schema": INSTRUCTION_SCHEMA,
    }
    return json.dumps(context, ensure_ascii=False)
