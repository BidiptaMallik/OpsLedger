
from typing import Any, Optional, TypedDict


class RetrievedPolicy(TypedDict, total=False):
    document_name: str
    section: str
    content: str
    relevance_score: float
    effective_date: str


class Citation(TypedDict, total=False):
    document_name: str
    section: str
    quoted_text: str


class OpsLedgerState(TypedDict, total=False):
    # User input
    user_query: str
    session_id: str
    conversation_history: list[dict[str, Any]]

    # Knowledge base retrieval
    retrieved_documents: list[RetrievedPolicy]
    relevant_policy_sections: list[str]
    search_query: str
    retrieval_method: str

    # Policy analysis
    policy_conflicts: list[str]
    applicable_rules: list[str]
    policy_analysis: str

    # Agent response
    answer: str
    citations: list[Citation]

    # Evidence and abstention
    evidence_found: bool
    answer_supported: bool
    confidence: Optional[float]
    abstained: bool
    abstention_reason: str

    # Escalation
    escalation_required: bool
    escalation_reason: str
    escalation_status: str

    # Refund workflow
    refund_details: dict[str, Any]
    refund_amount: Optional[float]
    refund_approved: bool
    refund_execution_status: str

    # Human review
    human_approval_required: bool
    human_approved: Optional[bool]
    human_feedback: str

    # Execution tracking
    current_step: str
    errors: list[str]

    order_id: str
    reason: str
    want: bool
    history: list[dict[str, Any]]
