from enum import Enum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class NodeType(str, Enum):
    ACTION = "ACTION"
    DECISION = "DECISION"
    START = "START"
    END = "END"


class DepartmentInfo(StrictModel):
    node_id: str = Field(alias="nodeId")
    department_name: str = Field(alias="departmentName")


class AddNodeCommand(StrictModel):
    action: Literal["add_node"]
    node_type: NodeType = Field(alias="nodeType")
    label: str
    department_name: str = Field(alias="departmentName")
    after_node_id: str | None = Field(default=None, alias="afterNodeId")


class AddEdgeCommand(StrictModel):
    action: Literal["add_edge"]
    source_node_id: str = Field(alias="sourceNodeId")
    target_node_id: str = Field(alias="targetNodeId")
    condition: str | None = None


class DeleteNodeCommand(StrictModel):
    action: Literal["delete_node"]
    node_id: str = Field(alias="nodeId")


class MoveNodeCommand(StrictModel):
    action: Literal["move_node"]
    node_id: str = Field(alias="nodeId")
    position: str


DiagramCommand = Annotated[
    AddNodeCommand | AddEdgeCommand | DeleteNodeCommand | MoveNodeCommand,
    Field(discriminator="action"),
]


class DiagramCommandRequest(StrictModel):
    prompt: str
    policy_id: str = Field(alias="policyId")
    current_diagram_json: str = Field(alias="currentDiagramJson")
    available_departments: list[DepartmentInfo] = Field(alias="availableDepartments")


class DiagramCommandResponse(StrictModel):
    commands: list[DiagramCommand]
    explanation: str
