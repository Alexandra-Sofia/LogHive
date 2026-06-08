from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional, Union

from pydantic import BaseModel, Field, model_validator


"""
Loghive API schemas.

Extends the original NoSQL-LOGS schemas with:
    * level field on all log types (CRITICAL, WARNING, INFO, DEBUG)
    * writtenAt timestamp for staleness tracking
    * StalenessMetadata response wrapper
"""

LogSet = Literal["ACCESS", "HDFS_DATAXCEIVER", "HDFS_NAMESYSTEM"]
LogLevel = Literal["CRITICAL", "WARNING", "INFO", "DEBUG"]

HttpMethod = Literal["GET", "POST", "PUT", "DELETE", "HEAD", "OPTIONS", "PATCH"]
DataXAction = Literal["receiving", "received", "served"]
NameSysAction = Literal["replicate", "update"]


class AccessFields(BaseModel):
    """Subdocument for ACCESS log entries."""

    remoteName: str = "-"
    authUser: str = "-"
    method: HttpMethod
    resource: str
    status: int
    referrer: str = "-"
    userAgent: str = "-"


class BaseLogCreate(BaseModel):
    """Fields common to all log types."""

    ts: datetime
    level: LogLevel
    sourceIp: Optional[str] = None
    destIp: Optional[str] = None
    blockId: Optional[int] = None
    sizeBytes: Optional[int] = None


class AccessLogCreate(BaseLogCreate):
    """Schema for ACCESS log ingestion."""

    logSet: Literal["ACCESS"]
    access: AccessFields
    actionType: Optional[str] = None

    @model_validator(mode="after")
    def _validate_access(self) -> AccessLogCreate:
        if self.sourceIp is None:
            raise ValueError("ACCESS log requires sourceIp")
        if self.actionType is None:
            self.actionType = self.access.method
        elif self.actionType != self.access.method:
            raise ValueError("ACCESS actionType must equal access.method")
        if self.blockId is not None:
            raise ValueError("ACCESS log must not include blockId")
        if self.destIp is not None:
            raise ValueError("ACCESS log must not include destIp")
        return self


class DataXLogCreate(BaseLogCreate):
    """Schema for HDFS_DATAXCEIVER log ingestion."""

    logSet: Literal["HDFS_DATAXCEIVER"]
    actionType: DataXAction

    @model_validator(mode="after")
    def _validate_datax(self) -> DataXLogCreate:
        if self.blockId is None:
            raise ValueError("HDFS_DATAXCEIVER log requires blockId")
        if self.sourceIp is None:
            raise ValueError("HDFS_DATAXCEIVER log requires sourceIp")
        if self.destIp is None:
            raise ValueError("HDFS_DATAXCEIVER log requires destIp")
        return self


class NameSysLogCreate(BaseLogCreate):
    """Schema for HDFS_NAMESYSTEM log ingestion."""

    logSet: Literal["HDFS_NAMESYSTEM"]
    actionType: NameSysAction

    @model_validator(mode="after")
    def _validate_namesys(self) -> NameSysLogCreate:
        if self.blockId is None:
            raise ValueError("HDFS_NAMESYSTEM log requires blockId")
        if self.actionType == "replicate":
            if self.sourceIp is None:
                raise ValueError("HDFS_NAMESYSTEM replicate requires sourceIp")
            if self.destIp is None:
                raise ValueError("HDFS_NAMESYSTEM replicate requires destIp")
            if self.sizeBytes is not None:
                raise ValueError("HDFS_NAMESYSTEM replicate should not include sizeBytes")
        if self.actionType == "update":
            if self.destIp is None:
                raise ValueError("HDFS_NAMESYSTEM update requires destIp")
            if self.sourceIp is not None:
                raise ValueError("HDFS_NAMESYSTEM update should not include sourceIp")
        return self


LogCreate = Union[AccessLogCreate, DataXLogCreate, NameSysLogCreate]


class UpvoteCreate(BaseModel):
    """Schema for upvote ingestion."""

    adminId: str = Field(..., description="Mongo ObjectId as hex string")
    logId: str = Field(..., description="Mongo ObjectId as hex string")


class AdminCreate(BaseModel):
    """Schema for administrator creation."""

    username: str
    email: str
    phone: str


class StalenessMetadata(BaseModel):
    """Staleness metadata appended to every read response."""

    tier: str
    served_at: datetime
    staleness_ms: Optional[float] = Field(
        None,
        description="Milliseconds between document write time and serve time. "
        "None when writtenAt is unavailable on the document.",
    )

