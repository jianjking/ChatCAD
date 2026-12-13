from __future__ import annotations

from copy import deepcopy
from typing import Any

from app.schemas import ModelDocument, Operation


class ModelCommandError(ValueError):
    pass


class ClarificationRequired(ModelCommandError):
    pass


def apply_instruction(current: ModelDocument, payload: dict[str, Any]) -> tuple[ModelDocument, str]:
    action = payload.get("action")
    if action == "clarify":
        raise ClarificationRequired(str(payload.get("question") or payload.get("message") or "请补充建模参数"))
    if action == "replace_model":
        model_payload = payload.get("model")
        if not isinstance(model_payload, dict):
            raise ModelCommandError("replace_model 必须包含 model 对象")
        return validated_model(model_payload), str(payload.get("message") or "已根据结构化指令重建模型。")

    candidate = deepcopy(current.model_dump())
    operations = candidate["operations"]
    by_id = {operation["id"]: operation for operation in operations}

    if action == "update_parameters":
        updates = payload.get("updates")
        if not isinstance(updates, list) or not updates:
            raise ModelCommandError("update_parameters 必须包含非空 updates")
        for update in updates:
            operation_id = str(update.get("operation_id", ""))
            parameter = str(update.get("parameter", ""))
            if operation_id not in by_id:
                raise ModelCommandError(f"引用不存在的对象 ID: {operation_id}")
            if not parameter:
                raise ModelCommandError("参数名不能为空")
            by_id[operation_id]["parameters"][parameter] = update.get("value")
    elif action == "add_operation":
        raw = payload.get("operation")
        if not isinstance(raw, dict):
            raise ModelCommandError("add_operation 必须包含 operation 对象")
        operation = Operation.model_validate(raw)
        if operation.id in by_id:
            raise ModelCommandError(f"对象 ID 已存在: {operation.id}")
        operations.append(operation.model_dump())
        by_id[operation.id] = operations[-1]
        if payload.get("outputs"):
            candidate["outputs"] = [str(item) for item in payload["outputs"]]
    elif action == "remove_operation":
        operation_id = str(payload.get("operation_id", ""))
        if operation_id not in by_id:
            raise ModelCommandError(f"引用不存在的对象 ID: {operation_id}")
        dependents = [operation["id"] for operation in operations if operation_id in operation.get("inputs", [])]
        if dependents:
            raise ModelCommandError(f"不能删除 {operation_id}，仍被 {', '.join(dependents)} 依赖")
        candidate["outputs"] = [output for output in candidate["outputs"] if output != operation_id]
        operations[:] = [operation for operation in operations if operation["id"] != operation_id]
        if not candidate["outputs"]:
            raise ModelCommandError("删除操作后模型没有输出对象")
    elif action == "replace_operation":
        raw = payload.get("operation")
        if not isinstance(raw, dict):
            raise ModelCommandError("replace_operation 必须包含 operation 对象")
        operation = Operation.model_validate(raw)
        operation_id = str(payload.get("operation_id") or operation.id)
        if operation_id not in by_id:
            raise ModelCommandError(f"引用不存在的对象 ID: {operation_id}")
        if operation.id != operation_id:
            raise ModelCommandError("replace_operation 必须保持原对象 ID")
        operations[:] = [operation.model_dump() if item["id"] == operation_id else item for item in operations]
    else:
        raise ModelCommandError(f"不支持的 action: {action}")

    return validated_model(candidate), str(payload.get("message") or "已应用参数化修改，未修改的结构保持不变。")


def validated_model(payload: dict[str, Any]) -> ModelDocument:
    model = ModelDocument.model_validate(payload)
    ids = {operation.id for operation in model.operations}
    if len(ids) != len(model.operations):
        raise ModelCommandError("存在重复的操作 ID")
    for operation in model.operations:
        for input_id in operation.inputs:
            if input_id not in ids:
                raise ModelCommandError(f"引用不存在的对象 ID: {input_id}")
    for output_id in model.outputs:
        if output_id not in ids:
            raise ModelCommandError(f"引用不存在的输出 ID: {output_id}")
    return model
