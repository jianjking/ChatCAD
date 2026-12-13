from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from app.schemas import ModelDocument, Operation, ParameterUpdate


OperationId = Annotated[str, Field(min_length=1, max_length=64)]


class PlannedOperation(Operation):
    model_config = ConfigDict(extra="forbid")

    parameters: dict[str, Any]
    inputs: list[OperationId]


class PlannedModel(ModelDocument):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    operations: list[PlannedOperation] = Field(min_length=1, max_length=200)
    outputs: list[OperationId] = Field(min_length=1, max_length=20)


class Instruction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = ""


class ReplaceModel(Instruction):
    action: Literal["replace_model"]
    model: PlannedModel


class UpdateParameters(Instruction):
    action: Literal["update_parameters"]
    updates: list[ParameterUpdate] = Field(min_length=1, max_length=200)


class AddOperation(Instruction):
    action: Literal["add_operation"]
    operation: PlannedOperation
    outputs: list[OperationId] = Field(min_length=1, max_length=20)


class RemoveOperation(Instruction):
    action: Literal["remove_operation"]
    operation_id: OperationId


class ReplaceOperation(Instruction):
    action: Literal["replace_operation"]
    operation_id: OperationId
    operation: PlannedOperation


class Clarify(Instruction):
    action: Literal["clarify"]
    question: str = Field(min_length=1)


INSTRUCTION = TypeAdapter(Annotated[
    ReplaceModel | UpdateParameters | AddOperation | RemoveOperation | ReplaceOperation | Clarify,
    Field(discriminator="action"),
])
INSTRUCTION_SCHEMA = INSTRUCTION.json_schema()
INSTRUCTION_SCHEMA.pop("discriminator")
