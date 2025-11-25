from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class OperatorCreate(BaseModel):
    name: str
    max_load: int = Field(gt=0)
    is_active: bool = True


class OperatorUpdate(BaseModel):
    name: Optional[str] = None
    max_load: Optional[int] = Field(None, gt=0)
    is_active: Optional[bool] = None


class OperatorResponse(BaseModel):
    id: int
    name: str
    is_active: bool
    max_load: int
    current_load: int = 0

    class Config:
        from_attributes = True


class LeadCreate(BaseModel):
    external_id: str
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None


class LeadResponse(BaseModel):
    id: int
    external_id: str
    name: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class SourceCreate(BaseModel):
    name: str
    description: Optional[str] = None


class SourceResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]

    class Config:
        from_attributes = True


class SourceOperatorConfigCreate(BaseModel):
    source_id: int
    operator_id: int
    weight: int = Field(gt=0)


class SourceOperatorConfigResponse(BaseModel):
    id: int
    source_id: int
    operator_id: int
    weight: int

    class Config:
        from_attributes = True


class ContactCreate(BaseModel):
    lead_external_id: str
    source_id: int
    message: Optional[str] = None
    lead_name: Optional[str] = None
    lead_phone: Optional[str] = None
    lead_email: Optional[str] = None


class ContactResponse(BaseModel):
    id: int
    lead_id: int
    source_id: int
    operator_id: Optional[int]
    message: Optional[str]
    is_active: bool
    created_at: datetime
    operator_name: Optional[str] = None

    class Config:
        from_attributes = True


class LeadWithContactsResponse(BaseModel):
    id: int
    external_id: str
    name: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    created_at: datetime
    contacts: list[ContactResponse]

    class Config:
        from_attributes = True


__all__ = [
    "OperatorCreate",
    "OperatorUpdate",
    "OperatorResponse",
    "LeadCreate",
    "LeadResponse",
    "LeadWithContactsResponse",
    "SourceCreate",
    "SourceResponse",
    "SourceOperatorConfigCreate",
    "SourceOperatorConfigResponse",
    "ContactCreate",
    "ContactResponse",
]

