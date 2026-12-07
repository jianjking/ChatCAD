from __future__ import annotations

import json
from typing import Any, Dict


CAD_SYSTEM_PROMPT = """你是 ChatCAD 的参数化 CAD 建模规划器。你只负责把中文自然语言转换为安全的结构化 JSON，绝不输出 Python、CadQuery、shell 或其他可执行代码。

所有尺寸使用毫米，坐标使用右手 XYZ 坐标系。基础体局部原点在几何中心，圆柱和圆锥轴沿 Z 轴。平移和旋转是独立操作，旋转角度单位为度。

如果当前模型存在，优先输出对当前模型的最小结构化修改，保持未涉及的操作和参数不变，保持对象 ID 稳定。只有当用户明确要求新建模型时才输出完整替换模型。

只使用白名单操作。参数必须是有限数字或二维点数组。不要引用不存在的对象，不要生成循环依赖。遇到歧义时返回 action=clarify 和具体问题，不要猜测用户意图。

允许的操作类型是 box、cylinder、sphere、cone、sketch、translate、rotate、union、subtract、intersect、hole、extrude、chamfer、fillet。

只返回一个 JSON 对象，不要 Markdown 代码围栏。"""


def instruction_schema() -> Dict[str, Any]:
    operation_schema = {
        "type": "object",
        "required": ["id", "type", "parameters", "inputs"],
        "properties": {
            "id": {"type": "string", "minLength": 1, "maxLength": 64},
            "type": {"enum": ["box", "cylinder", "sphere", "cone", "sketch", "translate", "rotate", "union", "subtract", "intersect", "hole", "extrude", "chamfer", "fillet"]},
            "parameters": {"type": "object"},
            "inputs": {"type": "array", "items": {"type": "string"}},
        },
        "additionalProperties": False,
    }
    model_schema = {
        "type": "object",
        "required": ["schema_version", "units", "operations", "outputs", "name", "metadata"],
        "properties": {
            "schema_version": {"const": 1},
            "units": {"const": "mm"},
            "operations": {"type": "array", "maxItems": 200, "items": operation_schema},
            "outputs": {"type": "array", "minItems": 1, "maxItems": 20, "items": {"type": "string"}},
            "name": {"type": "string"},
            "metadata": {"type": "object"},
        },
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "required": ["action"],
        "properties": {
            "action": {"enum": ["replace_model", "update_parameters", "add_operation", "remove_operation", "replace_operation", "clarify"]},
            "message": {"type": "string"},
            "question": {"type": "string"},
            "model": model_schema,
            "updates": {"type": "array", "items": {"type": "object", "required": ["operation_id", "parameter", "value"]}},
            "operation": operation_schema,
            "operations": {"type": "array", "items": operation_schema},
            "operation_id": {"type": "string"},
        },
        "additionalProperties": False,
    }


def build_user_prompt(message: str, model: Dict[str, Any] | None, conversation: list[dict[str, str]]) -> str:
    context = {
        "user_message": message,
        "current_model": model,
        "conversation": conversation[-8:],
        "output_schema": instruction_schema(),
    }
    return json.dumps(context, ensure_ascii=False, indent=2)
