"""
HopTrace Database Models
Full normalized PostgreSQL schema via SQLAlchemy ORM.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.core.database import Base


# ── Helpers ───────────────────────────────────────────────────────────────────
def uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        index=True,
    )


def now_utc() -> datetime:
    from datetime import timezone
    return datetime.now(timezone.utc)


# ── Users & Roles ─────────────────────────────────────────────────────────────
class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    permissions: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    users: Mapped[list["User"]] = relationship("User", back_populates="role")


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = uuid_pk()
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    username: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    role_id: Mapped[int | None] = mapped_column(ForeignKey("roles.id"), nullable=True)
    settings: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc, onupdate=now_utc
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    role: Mapped["Role | None"] = relationship("Role", back_populates="users")
    sessions: Mapped[list["Session"]] = relationship("Session", back_populates="user")
    queries: Mapped[list["Query"]] = relationship("Query", back_populates="user")
    experiments: Mapped[list["Experiment"]] = relationship("Experiment", back_populates="user")
    audit_logs: Mapped[list["AuditLog"]] = relationship("AuditLog", back_populates="user")


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    token: Mapped[str] = mapped_column(String(512), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ip_address: Mapped[str | None] = mapped_column(String(50), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    user: Mapped["User"] = relationship("User", back_populates="sessions")


# ── Providers ─────────────────────────────────────────────────────────────────
class Provider(Base):
    __tablename__ = "providers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    provider_type: Mapped[str] = mapped_column(String(50), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    capabilities: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    cost_per_1k_input: Mapped[float] = mapped_column(Float, default=0.0)
    cost_per_1k_output: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    queries: Mapped[list["Query"]] = relationship("Query", back_populates="provider")
    experiments: Mapped[list["Experiment"]] = relationship("Experiment", back_populates="provider")


# ── Queries & Reasoning Pipeline ──────────────────────────────────────────────
class Query(Base):
    __tablename__ = "queries"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    provider_id: Mapped[int | None] = mapped_column(ForeignKey("providers.id"), nullable=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    dataset_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    dataset_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="pending")
    final_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    corrected_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    ground_truth: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_hops: Mapped[int] = mapped_column(Integer, default=0)
    hallucination_count: Mapped[int] = mapped_column(Integer, default=0)
    overall_risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    correction_applied: Mapped[bool] = mapped_column(Boolean, default=False)
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    token_count_input: Mapped[int] = mapped_column(Integer, default=0)
    token_count_output: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    query_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_queries_user_created", "user_id", "created_at"),
        Index("ix_queries_status", "status"),
        Index("ix_queries_dataset", "dataset_name"),
    )

    user: Mapped["User | None"] = relationship("User", back_populates="queries")
    provider: Mapped["Provider | None"] = relationship("Provider", back_populates="queries")
    reasoning_hops: Mapped[list["ReasoningHop"]] = relationship(
        "ReasoningHop", back_populates="query", cascade="all, delete-orphan"
    )
    reasoning_graph: Mapped["ReasoningGraph | None"] = relationship(
        "ReasoningGraph", back_populates="query", uselist=False, cascade="all, delete-orphan"
    )
    hallucination_scores: Mapped[list["HallucinationScore"]] = relationship(
        "HallucinationScore", back_populates="query", cascade="all, delete-orphan"
    )
    propagations: Mapped[list["Propagation"]] = relationship(
        "Propagation", back_populates="query", cascade="all, delete-orphan"
    )
    corrections: Mapped[list["Correction"]] = relationship(
        "Correction", back_populates="query", cascade="all, delete-orphan"
    )


class ReasoningHop(Base):
    __tablename__ = "reasoning_hops"

    id: Mapped[uuid.UUID] = uuid_pk()
    query_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("queries.id", ondelete="CASCADE"), index=True
    )
    hop_index: Mapped[int] = mapped_column(Integer, nullable=False)
    hop_id: Mapped[str] = mapped_column(String(100), nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    citations: Mapped[list[str]] = mapped_column(JSON, default=list)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    dependency_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    semantic_embedding: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)
    hop_type: Mapped[str] = mapped_column(String(50), default="reasoning")
    is_hallucinated: Mapped[bool] = mapped_column(Boolean, default=False)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    hop_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    __table_args__ = (
        UniqueConstraint("query_id", "hop_id", name="uq_reasoning_hops_query_hop"),
        Index("ix_reasoning_hops_query_index", "query_id", "hop_index"),
    )

    query: Mapped["Query"] = relationship("Query", back_populates="reasoning_hops")
    hallucination_scores: Mapped[list["HallucinationScore"]] = relationship(
        "HallucinationScore", back_populates="hop"
    )


class ReasoningGraph(Base):
    __tablename__ = "reasoning_graphs"

    id: Mapped[uuid.UUID] = uuid_pk()
    query_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("queries.id", ondelete="CASCADE"), unique=True, index=True
    )
    node_count: Mapped[int] = mapped_column(Integer, default=0)
    edge_count: Mapped[int] = mapped_column(Integer, default=0)
    max_depth: Mapped[int] = mapped_column(Integer, default=0)
    graph_data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    layout_data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    is_dag: Mapped[bool] = mapped_column(Boolean, default=True)
    density: Mapped[float] = mapped_column(Float, default=0.0)
    avg_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    avg_risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc, onupdate=now_utc
    )

    query: Mapped["Query"] = relationship("Query", back_populates="reasoning_graph")
    edges: Mapped[list["GraphEdge"]] = relationship(
        "GraphEdge", back_populates="graph", cascade="all, delete-orphan"
    )


class GraphEdge(Base):
    __tablename__ = "graph_edges"

    id: Mapped[uuid.UUID] = uuid_pk()
    graph_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reasoning_graphs.id", ondelete="CASCADE"), index=True
    )
    source_hop_id: Mapped[str] = mapped_column(String(100), nullable=False)
    target_hop_id: Mapped[str] = mapped_column(String(100), nullable=False)
    dependency_strength: Mapped[float] = mapped_column(Float, default=1.0)
    semantic_similarity: Mapped[float] = mapped_column(Float, default=0.0)
    edge_type: Mapped[str] = mapped_column(String(50), default="dependency")
    edge_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    graph: Mapped["ReasoningGraph"] = relationship("ReasoningGraph", back_populates="edges")


# ── Hallucination ─────────────────────────────────────────────────────────────
class HallucinationScore(Base):
    __tablename__ = "hallucination_scores"

    id: Mapped[uuid.UUID] = uuid_pk()
    query_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("queries.id", ondelete="CASCADE"), index=True
    )
    hop_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("reasoning_hops.id", ondelete="SET NULL"), nullable=True, index=True
    )
    hop_label: Mapped[str] = mapped_column(String(100), nullable=False)
    factual_consistency: Mapped[float] = mapped_column(Float, default=0.0)
    semantic_consistency: Mapped[float] = mapped_column(Float, default=0.0)
    logical_consistency: Mapped[float] = mapped_column(Float, default=0.0)
    source_agreement: Mapped[float] = mapped_column(Float, default=0.0)
    embedding_similarity: Mapped[float] = mapped_column(Float, default=0.0)
    confidence_calibration: Mapped[float] = mapped_column(Float, default=0.0)
    external_evidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    composite_risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    is_hallucinated: Mapped[bool] = mapped_column(Boolean, default=False)
    hallucination_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_breakdown: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    query: Mapped["Query"] = relationship("Query", back_populates="hallucination_scores")
    hop: Mapped["ReasoningHop | None"] = relationship(
        "ReasoningHop", back_populates="hallucination_scores"
    )


# ── Propagation ───────────────────────────────────────────────────────────────
class Propagation(Base):
    __tablename__ = "propagations"

    id: Mapped[uuid.UUID] = uuid_pk()
    query_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("queries.id", ondelete="CASCADE"), index=True
    )
    origin_hop_id: Mapped[str] = mapped_column(String(100), nullable=False)
    affected_hop_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    propagation_depth: Mapped[int] = mapped_column(Integer, default=0)
    affected_node_count: Mapped[int] = mapped_column(Integer, default=0)
    max_dependency_strength: Mapped[float] = mapped_column(Float, default=0.0)
    risk_amplification: Mapped[float] = mapped_column(Float, default=0.0)
    graph_damage_score: Mapped[float] = mapped_column(Float, default=0.0)
    propagation_paths: Mapped[list[Any]] = mapped_column(JSON, default=list)
    analysis: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    query: Mapped["Query"] = relationship("Query", back_populates="propagations")


# ── Corrections ───────────────────────────────────────────────────────────────
class Correction(Base):
    __tablename__ = "corrections"

    id: Mapped[uuid.UUID] = uuid_pk()
    query_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("queries.id", ondelete="CASCADE"), index=True
    )
    hop_id: Mapped[str] = mapped_column(String(100), nullable=False)
    original_statement: Mapped[str] = mapped_column(Text, nullable=False)
    corrected_statement: Mapped[str] = mapped_column(Text, nullable=False)
    correction_type: Mapped[str] = mapped_column(String(100), default="selective")
    delta_score: Mapped[float] = mapped_column(Float, default=0.0)
    before_risk: Mapped[float] = mapped_column(Float, default=0.0)
    after_risk: Mapped[float] = mapped_column(Float, default=0.0)
    correction_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    query: Mapped["Query"] = relationship("Query", back_populates="corrections")


# ── Datasets ──────────────────────────────────────────────────────────────────
class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    hf_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    total_samples: Mapped[int] = mapped_column(Integer, default=0)
    train_samples: Mapped[int] = mapped_column(Integer, default=0)
    validation_samples: Mapped[int] = mapped_column(Integer, default=0)
    test_samples: Mapped[int] = mapped_column(Integer, default=0)
    task_type: Mapped[str] = mapped_column(String(50), default="qa")
    is_downloaded: Mapped[bool] = mapped_column(Boolean, default=False)
    is_preprocessed: Mapped[bool] = mapped_column(Boolean, default=False)
    cache_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    stats: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    downloaded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    evaluations: Mapped[list["Evaluation"]] = relationship("Evaluation", back_populates="dataset")


# ── Experiments ───────────────────────────────────────────────────────────────
class Experiment(Base):
    __tablename__ = "experiments"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    provider_id: Mapped[int | None] = mapped_column(ForeignKey("providers.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    dataset_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="created")
    num_samples: Mapped[int] = mapped_column(Integer, default=100)
    completed_samples: Mapped[int] = mapped_column(Integer, default=0)
    config: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    results: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    celery_task_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    __table_args__ = (Index("ix_experiments_status", "status"),)

    user: Mapped["User | None"] = relationship("User", back_populates="experiments")
    provider: Mapped["Provider | None"] = relationship("Provider", back_populates="experiments")
    evaluations: Mapped[list["Evaluation"]] = relationship(
        "Evaluation", back_populates="experiment", cascade="all, delete-orphan"
    )


class Evaluation(Base):
    __tablename__ = "evaluations"

    id: Mapped[uuid.UUID] = uuid_pk()
    experiment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"), index=True
    )
    dataset_id: Mapped[int | None] = mapped_column(ForeignKey("datasets.id"), nullable=True)
    query_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("queries.id"), nullable=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    predicted_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    ground_truth_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    exact_match: Mapped[float] = mapped_column(Float, default=0.0)
    f1_score: Mapped[float] = mapped_column(Float, default=0.0)
    precision: Mapped[float] = mapped_column(Float, default=0.0)
    recall: Mapped[float] = mapped_column(Float, default=0.0)
    hallucination_accuracy: Mapped[float] = mapped_column(Float, default=0.0)
    avg_risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    correction_rate: Mapped[float] = mapped_column(Float, default=0.0)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    token_cost: Mapped[float] = mapped_column(Float, default=0.0)
    hop_count: Mapped[int] = mapped_column(Integer, default=0)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    experiment: Mapped["Experiment"] = relationship("Experiment", back_populates="evaluations")
    dataset: Mapped["Dataset | None"] = relationship("Dataset", back_populates="evaluations")


# ── Logs & Audit ──────────────────────────────────────────────────────────────
class Log(Base):
    __tablename__ = "logs"

    id: Mapped[uuid.UUID] = uuid_pk()
    level: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    logger_name: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    extra: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, index=True)

    __table_args__ = (Index("ix_logs_level_created", "level", "created_at"),)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    changes: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    ip_address: Mapped[str | None] = mapped_column(String(50), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, index=True)

    user: Mapped["User | None"] = relationship("User", back_populates="audit_logs")


# ── Metrics ───────────────────────────────────────────────────────────────────
class Metric(Base):
    __tablename__ = "metrics"

    id: Mapped[uuid.UUID] = uuid_pk()
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    dimensions: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    period: Mapped[str] = mapped_column(String(20), default="daily")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, index=True)

    __table_args__ = (Index("ix_metrics_name_period_date", "metric_name", "period", "recorded_at"),)


# ── Settings ──────────────────────────────────────────────────────────────────
class AppSettings(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    value: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=now_utc, onupdate=now_utc
    )
