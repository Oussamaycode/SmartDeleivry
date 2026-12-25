from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PersonCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    phone: str = Field(min_length=3, max_length=30)
    address: str = Field(min_length=1)


class SenderRead(ORMModel):
    id: int
    first_name: str
    last_name: str
    email: EmailStr
    phone: str
    address: str


class RecipientRead(SenderRead):
    pass


class CourierCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=3, max_length=30)
    vehicle: str = Field(min_length=1, max_length=100)
    zone_id: int = Field(gt=0)


class CourierRead(ORMModel):
    id: int
    first_name: str
    last_name: str
    phone: str
    vehicle: str
    zone_id: int
