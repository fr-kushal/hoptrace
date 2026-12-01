"""
HopTrace++ Dataset Layer
Base dataset loader interface and registry.
All dataset loaders extend BaseDatasetLoader.
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

from backend.core.config import settings
from backend.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class DatasetSample:
    """Unified sample representation across all datasets."""

    id: str
    question: str
    answer: str
    supporting_facts: list[dict[str, Any]] = field(default_factory=list)
    context: list[dict[str, Any]] = field(default_factory=list)
    hop_count: int = 0
    level: str = "medium"
    split: str = "train"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "question": self.question,
            "answer": self.answer,
            "supporting_facts": self.supporting_facts,
            "context": self.context,
            "hop_count": self.hop_count,
            "level": self.level,
            "split": self.split,
            "metadata": self.metadata,
        }


@dataclass
class DatasetInfo:
    """Dataset metadata and statistics."""

    name: str
    display_name: str
    description: str
    hf_name: str
    version: str
    task_type: str
    total_samples: int = 0
    train_samples: int = 0
    validation_samples: int = 0
    test_samples: int = 0
    is_downloaded: bool = False
    is_preprocessed: bool = False
    cache_path: str | None = None
    stats: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "display_name": self.display_name,
            "description": self.description,
            "hf_name": self.hf_name,
            "version": self.version,
            "task_type": self.task_type,
            "total_samples": self.total_samples,
            "train_samples": self.train_samples,
            "validation_samples": self.validation_samples,
            "test_samples": self.test_samples,
            "is_downloaded": self.is_downloaded,
            "is_preprocessed": self.is_preprocessed,
            "cache_path": self.cache_path,
            "stats": self.stats,
        }


class BaseDatasetLoader(ABC):
    """Abstract base for all dataset loaders."""

    def __init__(self) -> None:
        self.cache_dir = Path(settings.DATASETS_DIR)
        self.hf_cache = Path(settings.HF_DATASETS_CACHE)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.hf_cache.mkdir(parents=True, exist_ok=True)
        os.environ["HF_DATASETS_CACHE"] = str(self.hf_cache)

    @property
    @abstractmethod
    def name(self) -> str:
        """Dataset identifier."""
        ...

    @property
    @abstractmethod
    def info(self) -> DatasetInfo:
        """Dataset metadata."""
        ...

    @abstractmethod
    def download(self) -> None:
        """Download and cache the dataset."""
        ...

    @abstractmethod
    def load_split(
        self,
        split: str = "validation",
        max_samples: int | None = None,
    ) -> list[DatasetSample]:
        """Load a dataset split."""
        ...

    def iterate_split(
        self,
        split: str = "validation",
        batch_size: int = 32,
    ) -> Iterator[list[DatasetSample]]:
        """Iterate over dataset in batches."""
        all_samples = self.load_split(split)
        for i in range(0, len(all_samples), batch_size):
            yield all_samples[i : i + batch_size]

    def compute_statistics(self, samples: list[DatasetSample]) -> dict[str, Any]:
        """Compute basic statistics over a set of samples."""
        if not samples:
            return {}

        questions = [s.question for s in samples]
        answers = [s.answer for s in samples]
        q_lengths = [len(q.split()) for q in questions]
        a_lengths = [len(a.split()) for a in answers]
        hop_counts = [s.hop_count for s in samples if s.hop_count > 0]

        stats: dict[str, Any] = {
            "count": len(samples),
            "avg_question_length": round(sum(q_lengths) / len(q_lengths), 2),
            "avg_answer_length": round(sum(a_lengths) / len(a_lengths), 2),
            "max_question_length": max(q_lengths),
            "min_question_length": min(q_lengths),
        }

        if hop_counts:
            stats["avg_hop_count"] = round(sum(hop_counts) / len(hop_counts), 2)
            stats["max_hop_count"] = max(hop_counts)

        # Level distribution
        levels: dict[str, int] = {}
        for s in samples:
            levels[s.level] = levels.get(s.level, 0) + 1
        stats["level_distribution"] = levels

        return stats

    def _cache_path(self, split: str) -> Path:
        return self.cache_dir / self.name / f"{split}.json"

    def _save_to_cache(self, samples: list[DatasetSample], split: str) -> None:
        path = self._cache_path(split)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump([s.to_dict() for s in samples], f, ensure_ascii=False, indent=2)
        logger.info("dataset_cached", dataset=self.name, split=split, count=len(samples))

    def _load_from_cache(self, split: str) -> list[DatasetSample] | None:
        path = self._cache_path(split)
        if not path.exists():
            return None
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return [DatasetSample(**item) for item in raw]


# ── Dataset Registry ──────────────────────────────────────────────────────────
_DATASET_REGISTRY: dict[str, type[BaseDatasetLoader]] = {}


def register_dataset(name: str) -> Any:
    """Decorator to register a dataset loader class."""
    def decorator(cls: type[BaseDatasetLoader]) -> type[BaseDatasetLoader]:
        _DATASET_REGISTRY[name] = cls
        return cls
    return decorator


def get_dataset_loader(name: str) -> BaseDatasetLoader:
    """Get a dataset loader instance by name."""
    if not _DATASET_REGISTRY:
        _import_all_loaders()
    if name not in _DATASET_REGISTRY:
        raise ValueError(f"Unknown dataset: {name}. Available: {list(_DATASET_REGISTRY.keys())}")
    return _DATASET_REGISTRY[name]()


def get_all_dataset_names() -> list[str]:
    """Return all registered dataset names."""
    if not _DATASET_REGISTRY:
        _import_all_loaders()
    return list(_DATASET_REGISTRY.keys())


def _import_all_loaders() -> None:
    """Import all loader modules to trigger registration."""
    from dataset_layer import loaders  # noqa: F401
