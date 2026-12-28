from typing import Literal, Optional
from pydantic import BaseModel, Field


class CompleteIn(BaseModel):
    commandId: Optional[str] = Field(default=None, max_length=128)
    outputKg: str = Field(min_length=1, max_length=32)
    greenInputKg: Optional[str] = Field(default=None, max_length=32)
    completedBy: Optional[str] = Field(default=None, max_length=64)


class VoidIn(BaseModel):
    commandId: Optional[str] = Field(default=None, max_length=128)
    reason: Optional[str] = Field(default=None, max_length=200)


class ReopenIn(BaseModel):
    commandId: Optional[str] = Field(default=None, max_length=128)


class ReservationIn(BaseModel):
    commandId: Optional[str] = Field(default=None, max_length=128)
    roastedLotId: int
    qtyGrams: int = Field(gt=0, le=1000000)
    orderNo: str = Field(min_length=1, max_length=64)


class CancelIn(BaseModel):
    commandId: Optional[str] = Field(default=None, max_length=128)


class CountIn(BaseModel):
    commandId: Optional[str] = Field(default=None, max_length=128)
    scope: Literal["GREEN", "ROASTED"]
    targetId: int
    countedGrams: int = Field(ge=0, le=100000000)
    note: Optional[str] = Field(default=None, max_length=200)
    countedBy: Optional[str] = Field(default=None, max_length=64)
