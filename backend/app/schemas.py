from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator


class DraftMeta(BaseModel):
    """Structured output the LLM must return. Validated before anything is stored."""

    cited_policy_id: str = Field(pattern=r"^POL-[A-Z]+-\d{4}-\d{3}$")
    confidence: float = Field(ge=0.0, le=1.0)
    needs_escalation: bool


class DecisionIn(BaseModel):
    action: Literal["approve", "edit", "reject"]
    final_text: Optional[str] = None
    reason: Optional[str] = None
    reviewer: str = Field(default="reviewer", min_length=1, max_length=60)

    @model_validator(mode="after")
    def check_required_fields(self):
        if self.action == "edit" and not (self.final_text and self.final_text.strip()):
            raise ValueError("final_text is required when action is 'edit'")
        if self.action == "reject" and not (self.reason and self.reason.strip()):
            raise ValueError("reason is required when action is 'reject'")
        return self
