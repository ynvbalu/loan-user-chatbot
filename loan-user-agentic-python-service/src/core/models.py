from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Dict, Any, Literal, Optional

from src.rag.strategy import SearchStrategy


class PolicySearchOptions(BaseModel):
    """Public choices for the optional document search selector."""
    default: SearchStrategy | None = None
    strategies: list[SearchStrategy] = Field(default_factory=list)


FinancialSource = Literal["regulation", "official_interpretation", "historical_manual"]


class UserInput(BaseModel):
    """Input model for processing natural language requests."""
    financial_source: FinancialSource | None = Field(
        default=None, description="Read-only public document scope. Never invokes the loan agent."
    )
    search_strategy: SearchStrategy | None = Field(
        default=None, description="Server-enabled policy search for this request. Defaults to semantic."
    )
    request_id: UUID | None = Field(default=None, description="Reuse only for the same submission")
    session_id: UUID | None = Field(default=None, description="Reuse a UUID for follow-up messages")
    text: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="The natural language text to process",
        example="Transfer loans from user1 to user2"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "text": "Transfer loans from user1 to user2"
            }
        }
    }

class LoanTransferRequest(BaseModel):
    """Request model for loan transfer operations."""
    fromUsername: str = Field(
        ...,
        description="Username of the source account",
        example="user1"
    )
    toUsername: str = Field(
        ...,
        description="Username of the destination account",
        example="user2"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "fromUsername": "user1",
                "toUsername": "user2"
            }
        }
    }

class LoanTransferResponse(BaseModel):
    """Response model for loan transfer operations."""
    status: str = Field(
        ...,
        description="Status of the operation (success/error)",
        example="success"
    )
    message: str = Field(
        ...,
        description="Detailed message about the operation result",
        example="Successfully transferred loans from user1 to user2"
    )
    details: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Additional details about the operation if available"
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "status": "success",
                "message": "Successfully transferred loans from user1 to user2",
                "details": {
                    "fromUsername": "user1",
                    "toUsername": "user2",
                    "timestamp": "2024-03-14T12:00:00Z"
                }
            }
        }
    }

class UserCountResponse(BaseModel):
    """Response model for user count operations."""
    status: str = Field(
        ...,
        description="Status of the operation (success/error)",
        example="success"
    )
    message: str = Field(
        ...,
        description="Detailed message about the operation result",
        example="There are 5 users in the system"
    )
    count: Optional[int] = Field(
        default=None,
        description="Total number of users in the system",
        example=5
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "status": "success",
                "message": "There are 5 users in the system",
                "count": 5
            }
        }
    }

class ResponseModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


class UserCountData(ResponseModel):
    user_count: int = Field(ge=0)


class LoanCountData(ResponseModel):
    username: str = Field(min_length=1)
    loan_count: int = Field(ge=0)


class AvailabilityData(ResponseModel):
    username: str = Field(min_length=1)
    ooo_status: bool


class TransferData(ResponseModel):
    from_username: str = Field(min_length=1)
    to_username: str = Field(min_length=1)


class PolicyTable(ResponseModel):
    """The exact header and rows in a workload quote, ending at the matched role."""
    headers: list[str] = Field(min_length=2, max_length=12)
    rows: list[list[str]] = Field(min_length=1, max_length=40)
    value_column: int = Field(ge=0)

    @model_validator(mode="after")
    def rectangular(self):
        if self.value_column >= len(self.headers) or any(len(r) != len(self.headers) for r in self.rows):
            raise ValueError("Inconsistent policy table")
        return self


class PolicyCitation(ResponseModel):
    reference: int = Field(ge=1, le=5)
    document_id: str = Field(pattern=r"^[A-Z][A-Z0-9-]*-[0-9]+$")
    version: str = Field(pattern=r"^[0-9]+\.[0-9]+$")
    section: str = Field(pattern=r"^[1-9][0-9]*$")
    heading: str = Field(min_length=1)
    page: int | None = Field(ge=1)
    quote: str = Field(min_length=1, max_length=900)
    table: PolicyTable | None = Field(default=None, exclude_if=lambda value: value is None)
    chunk_id: str = Field(pattern=r"^[0-9a-f]{64}$")


class PolicyData(ResponseModel):
    as_of: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    citations: list[PolicyCitation] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def ordered_references(self):
        if any(c.reference != i for i, c in enumerate(self.citations, 1)):
            raise ValueError("Policy references must be consecutive")
        return self


class FinancialCitation(ResponseModel):
    document_id: str = Field(pattern=r"^(?:CFPB-1024\.(?:30|31|40)|VA-26-3)$")
    title: str = Field(min_length=1)
    edition: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    anchor: str = Field(pattern=r"^[a-zA-Z0-9.-]+$")
    page: int | None = Field(ge=1)
    url: str
    quote: str = Field(min_length=1, max_length=4096)


class FinancialData(ResponseModel):
    source: FinancialSource
    historical: bool
    citations: list[FinancialCitation] = Field(min_length=1, max_length=5)
    retrieved: int = Field(ge=1, le=5)
    embedding_tokens: int | None = Field(ge=0)


ToolName = Literal["get_user_count", "check_user_loans", "check_user_ooo", "set_user_ooo", "transfer_loan",
                   "search_loan_policies", "search_financial_documents"]
ChatStatus = Literal["SUCCESS", "MESSAGE", "NEEDS_INPUT", "PENDING_APPROVAL", "CANCELLED",
                     "REJECTED", "ERROR", "UNCERTAIN", "TIMEOUT"]
ChatData = UserCountData | LoanCountData | AvailabilityData | TransferData | PolicyData | FinancialData


class ChatResponse(ResponseModel):
    """Only trusted tool results can carry successful business data."""
    message: str = Field(min_length=1, pattern=r"\S")
    status: ChatStatus
    tool_used: ToolName | None = None
    data: ChatData | None = None

    @model_validator(mode="after")
    def validate_outcome(self):
        if self.status == "SUCCESS":
            expected = {
                "get_user_count": UserCountData,
                "check_user_loans": LoanCountData,
                "check_user_ooo": AvailabilityData,
                "set_user_ooo": AvailabilityData,
                "transfer_loan": TransferData,
                "search_loan_policies": PolicyData,
                "search_financial_documents": FinancialData,
            }
            if not self.tool_used or not isinstance(self.data, expected[self.tool_used]):
                raise ValueError("Success requires matching tool data")
        elif self.status == "PENDING_APPROVAL":
            if self.tool_used != "transfer_loan" or not isinstance(self.data, TransferData):
                raise ValueError("A pending approval requires both transfer participants")
        elif self.data is not None:
            raise ValueError("Only successful actions and pending approvals have data")
        return self


class TokenUsage(ResponseModel):
    """Totals cover only calls with a complete provider report."""
    model_calls: int = Field(ge=0)
    reported_calls: int = Field(ge=0)
    usage_status: Literal["complete", "partial", "unavailable", "no_calls"]
    input_tokens: int | None = Field(ge=0)
    output_tokens: int | None = Field(ge=0)
    total_tokens: int | None = Field(ge=0)


class RequestMetrics(TokenUsage):
    estimated_cost_usd: float | None = Field(ge=0, allow_inf_nan=False, description="Estimated standard text cost in USD.")
    cost_status: Literal["estimated", "no_calls", "incomplete_usage", "unpriced_model", "unsupported_usage"]
    latency_ms: float = Field(ge=0, description="Server elapsed time, including session waits.")
    model_latency_ms: float = Field(ge=0, description="Sum of model runs, including field extraction.")
    tool_latency_ms: float = Field(ge=0, description="Sum of tool runs, including any nested model time.")
    tool_calls: int = Field(ge=0)


class RankedPassage(ResponseModel):
    rank: int = Field(ge=1, le=5)
    previous_rank: int | None = Field(ge=1)
    document_id: str = Field(pattern=r"^[A-Z][A-Z0-9.-]{1,63}$")
    version: str = Field(pattern=r"^(?:\d+\.\d+|\d{4}-\d{2}-\d{2})$")
    section: str = Field(pattern=r"^[a-zA-Z0-9.-]{1,80}$")
    page: int | None = Field(ge=1)
    excerpt: str = Field(min_length=1, max_length=220)
    sent: bool
    cited: bool


class RetrievalDetails(ResponseModel):
    strategy: SearchStrategy
    scope: Literal["policy"] | FinancialSource
    revision: str = Field(pattern=r"^[a-f0-9]{64}$")
    as_of: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    embedding_model: str | None = Field(pattern=r"^[a-zA-Z0-9._-]{1,80}$")
    vector_store: Literal["Qdrant"] | None
    candidates: int = Field(ge=0)
    retrieval_ms: float = Field(ge=0, allow_inf_nan=False)
    total_ms: float = Field(ge=0, allow_inf_nan=False)
    passages: list[RankedPassage] = Field(max_length=5)

    @model_validator(mode="after")
    def check_ranking(self):
        if (self.candidates < len(self.passages) or self.retrieval_ms > self.total_ms
                or (self.scope != "policy" and self.strategy != SearchStrategy.SEMANTIC)):
            raise ValueError("Inconsistent retrieval details")
        dense = self.strategy != SearchStrategy.KEYWORD
        if dense != bool(self.embedding_model) or dense != bool(self.vector_store):
            raise ValueError("Inconsistent search method")
        seen = set()
        for rank, hit in enumerate(self.passages, 1):
            if hit.rank != rank:
                raise ValueError("Invalid final order")
            if self.strategy == SearchStrategy.HYBRID_RERANKED:
                if not hit.previous_rank or hit.previous_rank > self.candidates or hit.previous_rank in seen:
                    raise ValueError("Invalid initial order")
                seen.add(hit.previous_rank)
            elif hit.previous_rank is not None:
                raise ValueError("Unexpected initial order")
        return self


class StructuredChatResponse(ChatResponse):
    metadata: RequestMetrics
    retrieval: RetrievalDetails | None = Field(default=None, exclude_if=lambda value: value is None)


class MetricsSummary(ResponseModel):
    """All stored requests in scope. Incomplete token or cost totals are null."""
    total_requests: int = 0
    replayed_requests: int = 0
    http_errors: int = 0
    model_calls: int = 0
    tool_calls: int = 0
    incomplete_usage_requests: int = 0
    missing_cost_requests: int = 0
    reported_tokens: int | None = None
    known_cost_usd: float | None = None
    total_tokens: int | None = 0
    estimated_cost_usd: float | None = 0.0
    average_latency_ms: float | None = None
