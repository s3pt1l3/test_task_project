from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class OperatorBase(BaseModel):
    name: str
    is_active: bool = True
    load_limit: int = 10


class OperatorCreate(OperatorBase):
    pass


class OperatorUpdate(BaseModel):
    name: Optional[str] = None
    is_active: Optional[bool] = None
    load_limit: Optional[int] = None


class OperatorResponse(OperatorBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class LeadBase(BaseModel):
    external_id: str
    phone: Optional[str] = None
    email: Optional[str] = None


class LeadCreate(LeadBase):
    pass


class LeadResponse(LeadBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class SourceBase(BaseModel):
    name: str
    bot_id: str


class SourceCreate(SourceBase):
    pass


class SourceResponse(SourceBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class SourceOperatorBase(BaseModel):
    operator_id: int
    weight: int


class SourceOperatorCreate(SourceOperatorBase):
    pass


class SourceOperatorResponse(SourceOperatorBase):
    id: int

    class Config:
        from_attributes = True


class SourceWithOperators(SourceResponse):
    operators: List[SourceOperatorResponse] = []


class InquiryBase(BaseModel):
    external_id: str
    bot_id: str
    message: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None


class InquiryCreate(InquiryBase):
    pass


class InquiryResponse(BaseModel):
    id: int
    lead_id: int
    source_id: int
    operator_id: Optional[int]
    status: str
    message: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class InquiryDetailResponse(InquiryResponse):
    lead: LeadResponse
    source: SourceResponse
    operator: Optional[OperatorResponse] = None


class LeadWithInquiries(LeadResponse):
    inquiries: List[InquiryResponse] = []

