from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class Operation(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    type: Literal[
        "box", "cylinder", "sphere", "cone", "translate", "rotate",
        "union", "subtract", "intersect", "extrude"
    ]
    parameters: Dict[str, float] = Field(default_factory=dict)
    inputs: List[str] = Field(default_factory=list)

    @field_validator("parameters")
    @classmethod
    def finite_parameters(cls, value: Dict[str, float]) -> Dict[str, float]:
        for key, number in value.items():
            if not isinstance(number, (int, float)) or number != number:
                raise ValueError(f"参数 {key} 必须是有限数字")
        return value


class ModelDocument(BaseModel):
    schema_version: int = 1
    units: Literal["mm"] = "mm"
    operations: List[Operation] = Field(default_factory=list, max_length=200)
    outputs: List[str] = Field(default_factory=list, max_length=20)
    name: str = "未命名模型"
    metadata: Dict[str, Any] = Field(default_factory=dict)


class BuildRequest(BaseModel):
    model: ModelDocument
    tolerance: float = Field(default=0.5, gt=0.05, le=5.0)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    model: Optional[ModelDocument] = None
    tolerance: float = Field(default=0.5, gt=0.05, le=5.0)


class ParameterUpdate(BaseModel):
    operation_id: str
    parameter: str
    value: float


class ExportRequest(BaseModel):
    model: ModelDocument
    format: Literal["step", "stl", "json"]
    tolerance: float = Field(default=0.5, gt=0.05, le=5.0)
