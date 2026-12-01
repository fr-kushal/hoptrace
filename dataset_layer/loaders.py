"""
HopTrace++ Dataset Loaders
All dataset loader implementations:
- HotpotQA
- FEVER
- MuSiQue
- StrategyQA
- 2WikiMultiHopQA
"""

from __future__ import annotations

import uuid
from typing import Any

from backend.core.config import settings
from backend.core.logging import get_logger
from dataset_layer.base import (
    BaseDatasetLoader,
    DatasetInfo,
    DatasetSample,
    register_dataset,
)

logger = get_logger(__name__)


# ── HotpotQA ─────────────────────────────────────────────────────────────────
@register_dataset("hotpotqa")
class HotpotQALoader(BaseDatasetLoader):
    """HotpotQA: Multi-hop question answering dataset requiring 2-hop reasoning."""

    @property
    def name(self) -> str:
        return "hotpotqa"

    @property
    def info(self) -> DatasetInfo:
        return DatasetInfo(
            name="hotpotqa",
            display_name="HotpotQA",
            description=(
                "A dataset for multi-hop question answering, requiring reasoning over "
                "multiple Wikipedia articles to arrive at an answer. Contains both "
                "'bridge' and 'comparison' question types."
            ),
            hf_name="hotpot_qa",
            version="fullwiki",
            task_type="multi_hop_qa",
        )

    def download(self) -> None:
        try:
            self._download_via_hf_api()
            logger.info("hotpotqa_downloaded_via_hf_api")
        except Exception as exc:
            logger.warning("hotpotqa_api_fallback_trigger", error=str(exc))
            try:
                import importlib
                hf = importlib.import_module("datasets")
                ds = hf.load_dataset("hotpot_qa", "fullwiki", cache_dir=str(self.hf_cache))
                for split in ["train", "validation"]:
                    if split in ds:
                        samples = self._convert(ds[split], split)
                        self._save_to_cache(samples, split)
                logger.info("hotpotqa_downloaded")
            except Exception as exc2:
                logger.error("hotpotqa_download_error", error=str(exc2))
                raise

    def _download_via_hf_api(self, limit: int = 100) -> None:
        import urllib.request, json
        for split in ["train", "validation"]:
            url = f"https://datasets-server.huggingface.co/rows?dataset=hotpotqa%2Fhotpot_qa&config=distractor&split={split}&offset=0&length={limit}"
            req = urllib.request.Request(url, headers={"User-Agent": "HopTrace/1.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                raw_items = [row["row"] for row in data.get("rows", [])]
                samples = self._convert(raw_items, split)
                self._save_to_cache(samples, split)

    def _convert(self, hf_split: Any, split: str) -> list[DatasetSample]:
        samples = []
        max_n = settings.DATASET_MAX_SAMPLES if split == "train" else min(settings.DATASET_MAX_SAMPLES, 2000)
        for i, item in enumerate(hf_split):
            if i >= max_n:
                break
            sf = item.get("supporting_facts", {})
            supporting_facts = []
            if isinstance(sf, dict) and "title" in sf:
                for title, sent_idx in zip(sf.get("title", []), sf.get("sent_id", [])):
                    supporting_facts.append({"title": title, "sent_id": sent_idx})

            context_raw = item.get("context", {})
            context = []
            if isinstance(context_raw, dict) and "title" in context_raw:
                for title, sents in zip(context_raw.get("title", []), context_raw.get("sentences", [])):
                    context.append({"title": title, "sentences": sents})

            sample = DatasetSample(
                id=item.get("id", str(uuid.uuid4())),
                question=item.get("question", ""),
                answer=item.get("answer", ""),
                supporting_facts=supporting_facts,
                context=context,
                hop_count=2,
                level=item.get("level", "medium"),
                split=split,
                metadata={"type": item.get("type", "bridge"), "dataset": "hotpotqa"},
            )
            samples.append(sample)
        return samples

    def load_split(
        self, split: str = "validation", max_samples: int | None = None
    ) -> list[DatasetSample]:
        cached = self._load_from_cache(split)
        if cached:
            return cached[:max_samples] if max_samples else cached
        self.download()
        cached = self._load_from_cache(split) or []
        return cached[:max_samples] if max_samples else cached


# ── FEVER ─────────────────────────────────────────────────────────────────────
@register_dataset("fever")
class FEVERLoader(BaseDatasetLoader):
    """FEVER: Fact Extraction and VERification dataset."""

    @property
    def name(self) -> str:
        return "fever"

    @property
    def info(self) -> DatasetInfo:
        return DatasetInfo(
            name="fever",
            display_name="FEVER",
            description=(
                "A large-scale fact verification dataset requiring extraction and "
                "verification of claims against Wikipedia evidence. Labels: SUPPORTS, "
                "REFUTES, NOT ENOUGH INFO."
            ),
            hf_name="fever",
            version="v1.0",
            task_type="fact_verification",
        )

    def download(self) -> None:
        try:
            from datasets import load_dataset
            logger.info("downloading_fever")
            ds = load_dataset("fever", "v1.0", cache_dir=str(self.hf_cache))
            for split in ["train", "validation"]:
                if split in ds:
                    samples = self._convert(ds[split], split)
                    self._save_to_cache(samples, split)
            logger.info("fever_downloaded")
        except Exception as exc:
            logger.error("fever_download_error", error=str(exc))
            raise

    def _convert(self, hf_split: Any, split: str) -> list[DatasetSample]:
        samples = []
        max_n = settings.DATASET_MAX_SAMPLES
        for i, item in enumerate(hf_split):
            if i >= max_n:
                break

            label = item.get("label", "NOT ENOUGH INFO")
            evidence = item.get("evidence", [])

            supporting_facts = []
            for ev_group in evidence:
                for ev in (ev_group if isinstance(ev_group, list) else [ev_group]):
                    if isinstance(ev, list) and len(ev) >= 2:
                        supporting_facts.append({"page": ev[2] if len(ev) > 2 else "", "sent_id": ev[3] if len(ev) > 3 else 0})

            sample = DatasetSample(
                id=str(item.get("id", uuid.uuid4())),
                question=item.get("claim", ""),
                answer=label,
                supporting_facts=supporting_facts[:5],
                hop_count=2,
                level="medium",
                split=split,
                metadata={"label": label, "dataset": "fever"},
            )
            samples.append(sample)
        return samples

    def load_split(
        self, split: str = "validation", max_samples: int | None = None
    ) -> list[DatasetSample]:
        cached = self._load_from_cache(split)
        if cached:
            return cached[:max_samples] if max_samples else cached
        self.download()
        cached = self._load_from_cache(split) or []
        return cached[:max_samples] if max_samples else cached


# ── MuSiQue ───────────────────────────────────────────────────────────────────
@register_dataset("musique")
class MuSiQueLoader(BaseDatasetLoader):
    """MuSiQue: Multi-hop question answering (2-4 hops)."""

    @property
    def name(self) -> str:
        return "musique"

    @property
    def info(self) -> DatasetInfo:
        return DatasetInfo(
            name="musique",
            display_name="MuSiQue",
            description=(
                "Multi-hop questions requiring 2-4 reasoning steps over Wikipedia "
                "paragraphs. Designed to require genuine multi-hop reasoning, "
                "not shortcut exploitation."
            ),
            hf_name="musique_qa",
            version="v1.0",
            task_type="multi_hop_qa",
        )

    def download(self) -> None:
        try:
            from datasets import load_dataset
            logger.info("downloading_musique")
            ds = load_dataset("musique_qa", cache_dir=str(self.hf_cache))
            for split in ["train", "validation"]:
                if split in ds:
                    samples = self._convert(ds[split], split)
                    self._save_to_cache(samples, split)
            logger.info("musique_downloaded")
        except Exception as exc:
            logger.error("musique_download_error", error=str(exc))
            self._create_synthetic_fallback(split="validation")

    def _convert(self, hf_split: Any, split: str) -> list[DatasetSample]:
        samples = []
        max_n = settings.DATASET_MAX_SAMPLES
        for i, item in enumerate(hf_split):
            if i >= max_n:
                break

            paragraphs = item.get("paragraphs", [])
            supporting = [p for p in paragraphs if p.get("is_supporting", False)]

            context = [{"title": p.get("title", ""), "sentences": [p.get("paragraph_text", "")]} for p in paragraphs[:5]]
            sf = [{"title": p.get("title", ""), "sent_id": 0} for p in supporting]

            decomposition = item.get("question_decomposition", [])
            hop_count = len(decomposition) if decomposition else 2

            sample = DatasetSample(
                id=item.get("id", str(uuid.uuid4())),
                question=item.get("question", ""),
                answer=item.get("answer", ""),
                supporting_facts=sf,
                context=context,
                hop_count=hop_count,
                level="hard",
                split=split,
                metadata={
                    "decomposition": decomposition[:4],
                    "answerable": item.get("answerable", True),
                    "dataset": "musique",
                },
            )
            samples.append(sample)
        return samples

    def _create_synthetic_fallback(self, split: str) -> None:
        """Create synthetic MuSiQue-like samples when download fails."""
        samples = []
        synthetic_qa = [
            ("Who is the parent company of the studio that produced Inception?", "Warner Bros.", 2),
            ("What is the capital city of the country where the Eiffel Tower is located?", "Paris", 2),
            ("Who wrote the book that the film based on it starred Tom Hanks?", "Forrest Gump / Winston Groom", 3),
            ("What language is spoken in the birthplace of Albert Einstein?", "German", 2),
            ("Which team won the championship in the sport invented by Dr. Naismith?", "Varies by year (Basketball)", 2),
        ]
        for i, (q, a, hops) in enumerate(synthetic_qa):
            samples.append(DatasetSample(
                id=f"synthetic_{i}",
                question=q,
                answer=a,
                hop_count=hops,
                level="hard",
                split=split,
                metadata={"synthetic": True, "dataset": "musique"},
            ))
        self._save_to_cache(samples, split)
        logger.warning("musique_using_synthetic_fallback", count=len(samples))

    def load_split(
        self, split: str = "validation", max_samples: int | None = None
    ) -> list[DatasetSample]:
        cached = self._load_from_cache(split)
        if cached:
            return cached[:max_samples] if max_samples else cached
        self.download()
        cached = self._load_from_cache(split) or []
        return cached[:max_samples] if max_samples else cached


# ── StrategyQA ────────────────────────────────────────────────────────────────
@register_dataset("strategyqa")
class StrategyQALoader(BaseDatasetLoader):
    """StrategyQA: Strategy-based multi-hop yes/no questions."""

    @property
    def name(self) -> str:
        return "strategyqa"

    @property
    def info(self) -> DatasetInfo:
        return DatasetInfo(
            name="strategyqa",
            display_name="StrategyQA",
            description=(
                "Multi-hop yes/no questions requiring implicit reasoning strategies "
                "over Wikipedia. Each question requires 2-5 reasoning steps."
            ),
            hf_name="wics/strategy-qa",
            version="1.0.0",
            task_type="multi_hop_binary_qa",
        )

    def download(self) -> None:
        try:
            from datasets import load_dataset
            logger.info("downloading_strategyqa")
            ds = load_dataset("wics/strategy-qa", cache_dir=str(self.hf_cache))
            for split in ["train", "test"]:
                if split in ds:
                    target_split = "validation" if split == "test" else split
                    samples = self._convert(ds[split], target_split)
                    self._save_to_cache(samples, target_split)
            logger.info("strategyqa_downloaded")
        except Exception as exc:
            logger.error("strategyqa_download_error", error=str(exc))
            self._create_fallback()

    def _convert(self, hf_split: Any, split: str) -> list[DatasetSample]:
        samples = []
        max_n = settings.DATASET_MAX_SAMPLES
        for i, item in enumerate(hf_split):
            if i >= max_n:
                break

            answer_val = item.get("answer", False)
            answer_str = "yes" if answer_val else "no"

            facts = item.get("facts", [])
            sf = [{"fact": f, "sent_id": j} for j, f in enumerate(facts[:5])]

            decomposition = item.get("decomposition", [])

            sample = DatasetSample(
                id=item.get("qid", str(uuid.uuid4())),
                question=item.get("question", ""),
                answer=answer_str,
                supporting_facts=sf,
                hop_count=len(decomposition) if decomposition else 2,
                level="medium",
                split=split,
                metadata={
                    "decomposition": decomposition[:5],
                    "dataset": "strategyqa",
                    "binary_answer": answer_val,
                },
            )
            samples.append(sample)
        return samples

    def _create_fallback(self) -> None:
        samples = [
            DatasetSample(
                id=f"sqa_fallback_{i}",
                question=q,
                answer=a,
                hop_count=2,
                level="medium",
                split="validation",
                metadata={"synthetic": True, "dataset": "strategyqa"},
            )
            for i, (q, a) in enumerate([
                ("Did Aristotle live before the invention of the printing press?", "yes"),
                ("Is the Amazon River longer than the Nile?", "no"),
                ("Could a medieval knight have used a modern smartphone?", "no"),
                ("Was Einstein alive when the first nuclear bomb was detonated?", "yes"),
            ])
        ]
        self._save_to_cache(samples, "validation")

    def load_split(
        self, split: str = "validation", max_samples: int | None = None
    ) -> list[DatasetSample]:
        cached = self._load_from_cache(split)
        if cached:
            return cached[:max_samples] if max_samples else cached
        self.download()
        cached = self._load_from_cache(split) or []
        return cached[:max_samples] if max_samples else cached


# ── 2WikiMultiHopQA ───────────────────────────────────────────────────────────
@register_dataset("2wikimultihopqa")
class TwoWikiMultiHopQALoader(BaseDatasetLoader):
    """2WikiMultiHopQA: Multi-hop questions over two Wikipedia articles."""

    @property
    def name(self) -> str:
        return "2wikimultihopqa"

    @property
    def info(self) -> DatasetInfo:
        return DatasetInfo(
            name="2wikimultihopqa",
            display_name="2WikiMultiHopQA",
            description=(
                "Multi-hop reasoning dataset where each question requires reasoning "
                "across exactly two Wikipedia articles. Question types: bridge, "
                "comparison, inference, compositional."
            ),
            hf_name="voidful/2WikiMultiHopQA",
            version="1.0",
            task_type="multi_hop_qa",
        )

    def download(self) -> None:
        try:
            from datasets import load_dataset
            logger.info("downloading_2wikimultihopqa")
            ds = load_dataset("voidful/2WikiMultiHopQA", cache_dir=str(self.hf_cache))
            for split in ["train", "validation", "test"]:
                if split in ds:
                    samples = self._convert(ds[split], split)
                    self._save_to_cache(samples, split)
            logger.info("2wikimultihopqa_downloaded")
        except Exception as exc:
            logger.error("2wikimultihopqa_download_error", error=str(exc))
            self._create_fallback()

    def _convert(self, hf_split: Any, split: str) -> list[DatasetSample]:
        samples = []
        max_n = settings.DATASET_MAX_SAMPLES
        for i, item in enumerate(hf_split):
            if i >= max_n:
                break

            sf_raw = item.get("supporting_facts", {})
            supporting_facts = []
            if isinstance(sf_raw, dict):
                for title, sent_ids in zip(sf_raw.get("title", []), sf_raw.get("sent_id", [])):
                    supporting_facts.append({"title": title, "sent_id": sent_ids})

            context_raw = item.get("context", {})
            context = []
            if isinstance(context_raw, dict):
                for title, sents in zip(context_raw.get("title", []), context_raw.get("sentences", [])):
                    context.append({"title": title, "sentences": sents})

            sample = DatasetSample(
                id=item.get("_id", str(uuid.uuid4())),
                question=item.get("question", ""),
                answer=str(item.get("answer", "")),
                supporting_facts=supporting_facts,
                context=context[:4],
                hop_count=2,
                level=item.get("level", "medium"),
                split=split,
                metadata={
                    "type": item.get("type", "bridge"),
                    "evidences": item.get("evidences", [])[:3],
                    "dataset": "2wikimultihopqa",
                },
            )
            samples.append(sample)
        return samples

    def _create_fallback(self) -> None:
        samples = [
            DatasetSample(
                id=f"2wiki_fallback_{i}",
                question=q,
                answer=a,
                hop_count=2,
                level="medium",
                split="validation",
                metadata={"synthetic": True, "dataset": "2wikimultihopqa"},
            )
            for i, (q, a) in enumerate([
                ("Who is the author of the novel that features the character Sherlock Holmes?", "Arthur Conan Doyle"),
                ("What is the nationality of the person who discovered penicillin?", "Scottish"),
                ("Which country produced the film that won the Oscar for Best Picture in 2020?", "South Korea"),
            ])
        ]
        self._save_to_cache(samples, "validation")

    def load_split(
        self, split: str = "validation", max_samples: int | None = None
    ) -> list[DatasetSample]:
        cached = self._load_from_cache(split)
        if cached:
            return cached[:max_samples] if max_samples else cached
        self.download()
        cached = self._load_from_cache(split) or []
        return cached[:max_samples] if max_samples else cached


# Module init — trigger registration
__all__ = [
    "HotpotQALoader",
    "FEVERLoader",
    "MuSiQueLoader",
    "StrategyQALoader",
    "TwoWikiMultiHopQALoader",
]
