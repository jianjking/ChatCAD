from __future__ import annotations

import math
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Operation(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    type: Literal[
        "box", "cylinder", "sphere", "cone", "sketch", "translate", "rotate",
        "union", "subtract", "intersect", "hole", "extrude", "chamfer", "fillet"
    ]
    parameters: Dict[str, Any] = Field(default_factory=dict)
    inputs: List[str] = Field(default_factory=list)

    @field_validator("parameters")
    @classmethod
    def finite_parameters(cls, value: Dict[str, Any]) -> Dict[str, Any]:
        def check(item: Any, name: str) -> None:
            if isinstance(item, bool) or isinstance(item, str):
                return
            if isinstance(item, (int, float)):
                if not math.isfinite(float(item)):
                    raise ValueError(f"参数 {name} 必须是有限数字")
                if abs(float(item)) > 1_000_000:
                    raise ValueError(f"参数 {name} 超出 1000000 的范围限制")
                return
            if isinstance(item, list):
                if len(item) > 1000:
                    raise ValueError(f"参数 {name} 数组长度不能超过 1000")
                for index, child in enumerate(item):
                    check(child, f"{name}[{index}]")
                return
            raise ValueError(f"参数 {name} 类型不受支持")

        for key, number in value.items():
            check(number, key)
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
    angular_tolerance: float = Field(default=0.5, gt=0.01, le=30.0)


class ParameterUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    operation_id: str = Field(min_length=1, max_length=64)
    parameter: str = Field(min_length=1)
    value: float | bool | str | list[list[float]]


class ExportRequest(BaseModel):
    model: ModelDocument
    format: Literal["step", "stl", "json"]
    tolerance: float = Field(default=0.5, gt=0.05, le=5.0)


class ExperimentRequest(BaseModel):
    model: ModelDocument
    tolerances: List[float] = Field(default_factory=lambda: [0.1, 0.25, 0.5, 1.0, 2.0], min_length=5, max_length=10)
    angular_tolerance: float = Field(default=0.5, gt=0.01, le=30.0)


class SettingsSaveRequest(BaseModel):
    api_key: str = Field(min_length=1, max_length=500)


class SettingsTestRequest(BaseModel):
    api_key: Optional[str] = Field(default=None, max_length=500)
