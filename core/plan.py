import uuid
from typing import List, Optional, Dict, Any, Literal

from pydantic import BaseModel, Field

StatusEnum = Literal["not_started", "in_progress", "completed", "failed"]


class Step(BaseModel):
    id: int
    description: str
    status: StatusEnum = Field(
        default="not_started",
        description="e.g., not_started, in_progress, completed, failed"
    )
    context: Optional[str] = Field(
        default=None,
        description="The context of this step."
    )
    result: Optional[str] = Field(
        default=None,
        description="The observation or result of executing this step."
    )
    tool_calls: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Record of tool calls made for this step."
    )


class Plan(BaseModel):
    id: str = Field(default_factory=lambda: f"plan_{uuid.uuid4().hex}")
    title: str
    user_request: str
    status: str = Field(default="not_started")
    steps: List[Step] = Field(default_factory=list)
