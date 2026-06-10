from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Literal


class DiagramCommandRequest(BaseModel):
    policy_id: str
    command: str = Field(
        ..., description="Comando en lenguaje natural para operar el diagrama"
    )


class DiagramOperation(BaseModel):
    op: Literal[
        "add_node", "connect_nodes", "set_condition", "assign_department", "move_node"
    ]
    label: str | None = None
    department: str | None = None
    node_type: str | None = None
    from_node: str | None = None
    to_node: str | None = None
    condition: str | None = None
    node_id: str | None = None
    position_x: float | None = None
    position_y: float | None = None


class DiagramCommandResponse(BaseModel):
    success: bool
    applied_operations: list[DiagramOperation]
    updated_node_ids: list[str]
