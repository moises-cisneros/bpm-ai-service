from pydantic import BaseModel, Field


class ReportRequest(BaseModel):
    text: str = Field(..., description="Descripción en lenguaje natural de la consulta")


class MongoQueryResult(BaseModel):
    data: list[dict]
    columns: list[str]
    row_count: int
    pipeline: list[dict]
