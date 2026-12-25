from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ZoneCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    postal_code: str = Field(min_length=1, max_length=12)


class ZoneRead(ORMModel):
    id: int
    name: str
    postal_code: str
