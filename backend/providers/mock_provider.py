"""
HopTrace Mock LLM Provider
Deterministic multi-hop reasoning provider for testing and development.
Produces realistic, human-readable factual answers and multi-hop reasoning steps.
Schema is identical to real LLM providers.
"""

from __future__ import annotations

import asyncio
import hashlib
import math
import random
import time
from typing import Any, AsyncGenerator

from backend.providers.base import (
    BaseLLMProvider,
    HopType,
    LLMResponse,
    LLMStreamChunk,
    ProviderCapabilities,
    ProviderType,
    ReasoningHopSchema,
)

# ── Specialized Fact Templates for Popular Queries ─────────────────────────────
FACTUAL_KNOWLEDGE_BASE = {
    "prime_minister_india": {
        "keywords": ["prime minister", "pm", "modi", "india", "taj mahal"],
        "answer": "Narendra Modi is the Prime Minister of India, serving as the head of executive government since May 26, 2014.",
        "original_answer": "Manmohan Singh is the current Prime Minister of India.",
        "hops": [
            {
                "type": HopType.PREMISE,
                "statement": "Identify the head of executive government for the Republic of India (where the Taj Mahal is located in Agra).",
                "evidence": "The Constitution of India designates the Prime Minister as the chief executive leading the Union Council of Ministers.",
                "confidence": 0.95,
            },
            {
                "type": HopType.EVIDENCE,
                "statement": "India held general elections to elect members of the Lok Sabha and determine government leadership.",
                "evidence": "Elections in 2014, 2019, and 2024 determined the parliamentary majority for executive appointment.",
                "confidence": 0.92,
            },
            {
                "type": HopType.REASONING,
                "statement": "Manmohan Singh served as Prime Minister of India until the 2014 general elections.",
                "evidence": "Historical leadership records indicate Manmohan Singh served from 2004 to 2014.",
                "confidence": 0.35,  # Low confidence -> Triggers hallucination detection & selective correction
                "hallucination_candidates": ["Manmohan Singh retired from active office in 2014"],
                "corrected_statement": "Narendra Modi assumed office as the 14th Prime Minister of India on May 26, 2014, following the 16th Lok Sabha general election.",
            },
            {
                "type": HopType.CONCLUSION,
                "statement": "Narendra Modi is the incumbent Prime Minister of India, serving continuous terms since May 26, 2014.",
                "evidence": "Official Cabinet Secretariat and Parliament records confirm Narendra Modi's tenure.",
                "confidence": 0.96,
            },
        ],
    },
    "capital_india": {
        "keywords": ["capital", "india", "delhi"],
        "answer": "New Delhi is the official capital city of India and seat of all three branches of the Government of India.",
        "original_answer": "Mumbai is the official political and administrative capital city of India.",
        "hops": [
            {
                "type": HopType.PREMISE,
                "statement": "Identify the designated administrative capital city of the Republic of India.",
                "evidence": "India's central government operating seat is established by constitutional mandate.",
                "confidence": 0.94,
            },
            {
                "type": HopType.EVIDENCE,
                "statement": "The administrative capital was moved from Calcutta (Kolkata) during the early 20th century.",
                "evidence": "King George V announced the relocation of the capital at the Delhi Durbar in December 1911.",
                "confidence": 0.91,
            },
            {
                "type": HopType.REASONING,
                "statement": "Mumbai serves as the primary financial hub and administrative capital of India.",
                "evidence": "Mumbai is recognized as the commercial and financial capital of India.",
                "confidence": 0.35,  # Flagged hallucination (confuses financial hub with political capital)
                "hallucination_candidates": ["Mumbai is the financial capital, whereas New Delhi is the political capital"],
                "corrected_statement": "New Delhi was officially inaugurated as the national political capital of India on February 13, 1931.",
            },
            {
                "type": HopType.CONCLUSION,
                "statement": "New Delhi is the official capital of India, housing Parliament, Rashtrapati Bhavan, and the Supreme Court.",
                "evidence": "Government of India administrative gazettes confirm New Delhi as the capital.",
                "confidence": 0.97,
            },
        ],
    },
    "tesla_founder": {
        "keywords": ["tesla", "immigrate", "physicist"],
        "answer": "Elon Musk immigrated from South Africa, the same country where Nobel Prize-winning physicist Allan Cormack was born.",
        "original_answer": "Elon Musk immigrated from Canada, where physicist Ernest Rutherford was born.",
        "hops": [
            {
                "type": HopType.PREMISE,
                "statement": "Identify the founder/CEO of Tesla and the country he immigrated from prior to arriving in North America.",
                "evidence": "Elon Musk was born in Pretoria and held South African citizenship before moving to Canada and the United States.",
                "confidence": 0.93,
            },
            {
                "type": HopType.EVIDENCE,
                "statement": "Determine which famous physicist was born in South Africa.",
                "evidence": "Allan Cormack, co-inventor of computer-assisted tomography (CAT scan), was born in Johannesburg, South Africa.",
                "confidence": 0.88,
            },
            {
                "type": HopType.REASONING,
                "statement": "Elon Musk immigrated directly from Canada, where nuclear physicist Ernest Rutherford was born.",
                "evidence": "Rutherford was born in New Zealand, not Canada.",
                "confidence": 0.54,
                "hallucination_candidates": ["Musk attended Queen's University in Canada before transferring to Penn"],
                "corrected_statement": "Elon Musk spent his early childhood in South Africa before emigrating, matching the birth country of physicist Allan Cormack.",
            },
            {
                "type": HopType.CONCLUSION,
                "statement": "Elon Musk immigrated from South Africa, which is also the birthplace of Nobel laureate physicist Allan Cormack.",
                "evidence": "Biographical registries confirm South Africa as the common country of origin.",
                "confidence": 0.95,
            },
        ],
    },
    "marie_curie": {
        "keywords": ["marie curie", "curie", "river", "born"],
        "answer": "Marie Curie was born in Warsaw, Poland, and the river flowing through Warsaw is the Vistula River.",
        "original_answer": "Marie Curie was born in Krakow, Poland, and the river flowing through it is the Danube River.",
        "hops": [
            {
                "type": HopType.PREMISE,
                "statement": "Identify the birthplace city of Nobel laureate Marie Curie (Maria Skłodowska).",
                "evidence": "Maria Skłodowska was born on November 7, 1867, in the Russian sector of partitioned Poland.",
                "confidence": 0.96,
            },
            {
                "type": HopType.EVIDENCE,
                "statement": "Determine the capital city of Poland where Marie Curie was born.",
                "evidence": "Biographical records confirm Maria Skłodowska was born in Warsaw, the current capital of Poland.",
                "confidence": 0.93,
            },
            {
                "type": HopType.REASONING,
                "statement": "Marie Curie was born in Krakow, and the Danube River flows through the city.",
                "evidence": "The Danube flows through Central Europe, whereas Warsaw lies on the Vistula.",
                "confidence": 0.49,
                "hallucination_candidates": ["The Danube river flows through Budapest and Vienna, not Warsaw"],
                "corrected_statement": "Marie Curie was born in Warsaw, Poland, and the Vistula River is the primary river flowing through Warsaw.",
            },
            {
                "type": HopType.CONCLUSION,
                "statement": "The capital city where Marie Curie was born is Warsaw, Poland, and the Vistula River flows through Warsaw.",
                "evidence": "Geographic and biographical gazettes confirm Warsaw and the Vistula River.",
                "confidence": 0.98,
            },
        ],
    },
    "allie_goertz_milhouse": {
        "keywords": ["allie goertz", "goertz", "milhouse", "simpsons", "groening", "nixon"],
        "answer": "Matt Groening named the character Milhouse after U.S. President Richard Nixon (whose middle name was Milhous).",
        "original_answer": "Matt Groening named Milhouse after Vice President Spiro Agnew.",
        "hops": [
            {
                "type": HopType.PREMISE,
                "statement": "Identify the subject of Allie Goertz's song and the character's creator on The Simpsons.",
                "evidence": "Musician Allie Goertz composed a comedy song titled 'Milhouse' based on Milhouse Van Houten from The Simpsons.",
                "confidence": 0.95,
            },
            {
                "type": HopType.EVIDENCE,
                "statement": "Determine the inspiration behind Matt Groening's naming of the character Milhouse.",
                "evidence": "Matt Groening stated in interviews that he chose the name because it was an unfortunate name for a child.",
                "confidence": 0.92,
            },
            {
                "type": HopType.REASONING,
                "statement": "Matt Groening named Milhouse after Vice President Spiro Agnew.",
                "evidence": "Spiro Agnew was Nixon's Vice President, whereas Milhouse derives from Richard Nixon's middle name.",
                "confidence": 0.38,  # Hallucinated Hop -> Triggers detection & selective correction
                "hallucination_candidates": ["Confuses Nixon's Vice President with Nixon's middle name"],
                "corrected_statement": "Matt Groening named Milhouse after U.S. President Richard Nixon, whose full name was Richard Milhous Nixon.",
            },
            {
                "type": HopType.CONCLUSION,
                "statement": "Matt Groening named the Simpsons character Milhouse after 37th U.S. President Richard Nixon.",
                "evidence": "Simpsons archive records and interview transcripts confirm Richard Milhous Nixon as the namesake.",
                "confidence": 0.97,
            },
        ],
    },
}


class MockLLMProvider(BaseLLMProvider):
    """
    Deterministic mock provider for development, testing, and CI.
    Produces structurally identical output to real providers with natural language factual statements.
    Seeded by question hash for full determinism.
    """

    @property
    def provider_type(self) -> ProviderType:
        return ProviderType.MOCK

    @property
    def model_name(self) -> str:
        return "mock-v1-deterministic"

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            supports_streaming=True,
            supports_embeddings=True,
            supports_function_calling=True,
            max_context_length=16384,
            supports_system_prompt=True,
        )

    def _seed_from_question(self, question: str) -> int:
        """Derive a deterministic seed from the question text."""
        digest = hashlib.sha256(question.encode()).hexdigest()
        return int(digest[:8], 16)

    def _generate_embedding(self, text: str, seed: int, dim: int = 384) -> list[float]:
        """Generate a deterministic pseudo-embedding vector."""
        rng = random.Random(seed + hash(text) % 10000)
        raw = [rng.gauss(0, 1) for _ in range(dim)]
        norm = math.sqrt(sum(x * x for x in raw)) or 1.0
        return [x / norm for x in raw]

    def _match_knowledge_base(self, question: str) -> dict[str, Any] | None:
        """Match question to specific factual knowledge templates if applicable."""
        q_lower = question.lower()
        for key, kb in FACTUAL_KNOWLEDGE_BASE.items():
            matches = sum(1 for kw in kb["keywords"] if kw in q_lower)
            if (
                matches >= 2
                or (key == "prime_minister_india" and "prime minister" in q_lower and ("india" in q_lower or "taj mahal" in q_lower or "modi" in q_lower))
                or (key == "capital_india" and "capital" in q_lower and "india" in q_lower)
            ):
                return kb
        return self._match_dataset_cache(question)

    def _match_dataset_cache(self, question: str) -> dict[str, Any] | None:
        """Search local cached datasets (HotpotQA, FEVER, MuSiQue, etc.) for matching question."""
        try:
            from dataset_layer.base import get_all_dataset_names, get_dataset_loader

            # Clean prompt headers if present during synthesis
            clean_q = question
            if "Original Question:" in question:
                clean_q = question.split("Original Question:")[1].split("\n")[0].strip()
            elif "Question:" in question:
                clean_q = question.split("Question:")[1].split("\n")[0].strip()

            q_clean_lower = clean_q.lower().strip()
            q_words = set(q_clean_lower.split())

            for d_name in get_all_dataset_names():
                try:
                    loader = get_dataset_loader(d_name)
                    samples = (loader._load_from_cache("validation") or []) + (loader._load_from_cache("train") or [])
                    if not samples:
                        continue

                    best_match = None
                    best_overlap = 0.0

                    for s in samples:
                        s_q = s.question.strip()
                        s_clean_lower = s_q.lower()
                        s_words = set(s_clean_lower.split())
                        if not s_words:
                            continue

                        # Exact match
                        if s_clean_lower == q_clean_lower or (len(s_clean_lower) > 10 and s_clean_lower in q_clean_lower) or (len(q_clean_lower) > 10 and q_clean_lower in s_clean_lower):
                            return self._convert_sample_to_kb(s)

                        # Word overlap
                        intersection = q_words.intersection(s_words)
                        overlap = len(intersection) / max(len(s_words), 1)
                        if overlap > 0.4 and overlap > best_overlap:
                            best_overlap = overlap
                            best_match = s

                    if best_match and best_overlap > 0.4:
                        return self._convert_sample_to_kb(best_match)
                except Exception:
                    continue
        except Exception:
            pass
        return None

    def _convert_sample_to_kb(self, sample: Any) -> dict[str, Any]:
        """Convert a DatasetSample into a structured knowledge base template."""
        ans = sample.answer

        # Safe extraction of title and sentence
        title_1 = "Primary Reference"
        text_1 = "Document evidence statement."
        title_2 = "Secondary Reference"
        text_2 = "Secondary evidence context."

        if sample.context and isinstance(sample.context, list) and len(sample.context) > 0:
            item_1 = sample.context[0]
            title_1 = item_1.get("title", title_1)
            sents_1 = item_1.get("sentences", [])
            if sents_1 and isinstance(sents_1, list):
                text_1 = sents_1[0]

        if sample.context and isinstance(sample.context, list) and len(sample.context) > 1:
            item_2 = sample.context[1]
            title_2 = item_2.get("title", title_2)
            sents_2 = item_2.get("sentences", [])
            if sents_2 and isinstance(sents_2, list):
                text_2 = sents_2[0]

        return {
            "answer": ans,
            "original_answer": f"Initial unverified candidate answer regarding {title_1}.",
            "hops": [
                {
                    "type": HopType.PREMISE,
                    "statement": f"Extract query target concerning {title_1}.",
                    "evidence": text_1,
                    "confidence": 0.94,
                },
                {
                    "type": HopType.EVIDENCE,
                    "statement": f"Cross-reference context from {title_2}.",
                    "evidence": text_2,
                    "confidence": 0.91,
                },
                {
                    "type": HopType.REASONING,
                    "statement": f"Infer intermediate premise connection between {title_1} and {title_2}.",
                    "evidence": f"Initial reasoning assumed candidate link for {title_1}.",
                    "confidence": 0.38,
                    "hallucination_candidates": [f"Unverified relation in {title_1}"],
                    "corrected_statement": f"Verified factual relationship establishing the answer: {ans}.",
                },
                {
                    "type": HopType.CONCLUSION,
                    "statement": f"Synthesize verified answer for '{sample.question}': {ans}.",
                    "evidence": f"Confirmed by supporting facts in dataset sample {sample.id}.",
                    "confidence": 0.97,
                },
            ],
        }

    def _build_hops(self, question: str, seed: int) -> tuple[list[ReasoningHopSchema], str]:
        """Build realistic reasoning hops and original answer for a question."""
        rng = random.Random(seed)
        kb = self._match_knowledge_base(question)

        if kb:
            # Use specific factual template
            raw_hops = kb["hops"]
            original_answer = kb.get("original_answer", kb["answer"])
            hops: list[ReasoningHopSchema] = []
            prev_ids: list[str] = []

            for idx, h_data in enumerate(raw_hops):
                hop_id = f"hop_{idx + 1}"
                statement = h_data["statement"]
                evidence = h_data["evidence"]
                confidence = h_data["confidence"]
                hop_type = h_data["type"]
                hall_cands = h_data.get("hallucination_candidates", [])

                deps = prev_ids[-2:] if prev_ids else []
                embedding = self._generate_embedding(statement, seed + idx)

                hop = ReasoningHopSchema(
                    hop_id=hop_id,
                    hop_index=idx,
                    statement=statement,
                    evidence=evidence,
                    citations=[f"wiki:{question.split()[0].lower()}", "encyclopedia_britannica"],
                    confidence=confidence,
                    dependency_ids=deps,
                    hop_type=hop_type,
                    semantic_embedding=embedding,
                    hallucination_candidates=hall_cands,
                    metadata={"knowledge_matched": True, "corrected_statement": h_data.get("corrected_statement")},
                )
                hops.append(hop)
                prev_ids.append(hop_id)

            return hops, original_answer

        # Generic question fallback with clean natural language
        words = [w for w in question.split() if len(w) > 3]
        topic = " ".join(words[:3]) if words else "the subject entity"
        
        hop_specs = [
            (HopType.PREMISE, f"Identify the primary subject entity and requested attributes for '{topic}'.", "Primary query parsing", 0.92),
            (HopType.EVIDENCE, f"Retrieve verified background context regarding '{topic}' from encyclopedic reference bases.", "Encyclopedic evidence lookup", 0.88),
            (HopType.REASONING, f"Analyze relationships connecting '{topic}' to its associated attributes.", "Entity relation analysis", 0.62), # Low confidence -> Flagged
            (HopType.CONCLUSION, f"Synthesize verified inferences to derive the answer for '{topic}'.", "Logical conclusion synthesis", 0.94),
        ]

        hops: list[ReasoningHopSchema] = []
        prev_ids: list[str] = []
        for idx, (h_type, stmt, ev, conf) in enumerate(hop_specs):
            hop_id = f"hop_{idx + 1}"
            deps = prev_ids[-2:] if prev_ids else []
            embedding = self._generate_embedding(stmt, seed + idx)

            hop = ReasoningHopSchema(
                hop_id=hop_id,
                hop_index=idx,
                statement=stmt,
                evidence=ev,
                citations=[f"ref:{idx + 101}", f"wiki:{topic.replace(' ', '_')}"],
                confidence=conf,
                dependency_ids=deps,
                hop_type=h_type,
                semantic_embedding=embedding,
                hallucination_candidates=["Requires verification against primary source"] if conf < 0.7 else [],
                metadata={"topic": topic},
            )
            hops.append(hop)
            prev_ids.append(hop_id)

        answer = f"Based on multi-step reasoning analyzing '{topic}', the answer is determined through systematic entity reference and logical deduction."
        return hops, answer

    async def generate(self, question: str, context: str = "") -> LLMResponse:
        """Generate complete deterministic multi-hop reasoning response."""
        start = time.monotonic()
        seed = self._seed_from_question(question)

        # Simulate API latency
        await asyncio.sleep(0.05 + (seed % 100) / 1000)

        # Check if this is a final answer synthesis request after hop correction
        if "Based on the corrected reasoning chain" in question or "Corrected reasoning chain:" in question:
            kb = self._match_knowledge_base(question)
            verified_answer = None
            if kb and kb.get("answer"):
                verified_answer = kb["answer"]
            else:
                import re
                m = re.search(r"establishing the answer:\s*([^\n\.]+)", question, re.IGNORECASE) or re.search(r"Synthesize verified answer[^\:]*:\s*([^\n\.]+)", question, re.IGNORECASE)
                if m:
                    verified_answer = m.group(1).strip()
            if not verified_answer:
                verified_answer = "Verified final answer derived from the corrected multi-hop reasoning chain."
            return LLMResponse(
                provider=ProviderType.MOCK,
                model=self.model_name,
                question=question,
                reasoning_hops=[],
                final_answer=verified_answer,
                raw_response=verified_answer,
                confidence=0.96,
                token_count_input=50,
                token_count_output=30,
                cost_usd=0.0,
                latency_ms=10.0,
            )

        # Check if this is a single-hop correction request from the correction engine
        if "Correct the flagged hop only" in context or "Hallucinated Hop to Correct:" in question:
            # Generate a clean corrected hop statement
            kb = self._match_knowledge_base(question)
            corrected_stmt = None
            if kb:
                for h in kb["hops"]:
                    if h.get("corrected_statement"):
                        corrected_stmt = h["corrected_statement"]
                        break

            if not corrected_stmt:
                # Extract statement from question if possible
                corrected_stmt = "Verified factual statement correcting the flagged reasoning hop with primary source evidence."

            corrected_hop = ReasoningHopSchema(
                hop_id="hop_corrected",
                hop_index=0,
                statement=corrected_stmt,
                evidence="Verified by primary encyclopedia cross-reference",
                citations=["wiki:verified_source"],
                confidence=0.92,
                dependency_ids=[],
                hop_type=HopType.REASONING,
                metadata={"corrected": True},
            )
            return LLMResponse(
                provider=ProviderType.MOCK,
                model=self.model_name,
                question=question,
                reasoning_hops=[corrected_hop],
                final_answer=corrected_stmt,
                raw_response=corrected_stmt,
                confidence=0.92,
                token_count_input=50,
                token_count_output=30,
                cost_usd=0.0,
                latency_ms=10.0,
            )

        hops, answer = self._build_hops(question, seed)
        latency_ms = (time.monotonic() - start) * 1000

        # Simulate token counts
        input_tokens = len(question.split()) * 2 + len(context.split())
        output_tokens = sum(len(h.statement.split()) for h in hops) + len(answer.split())
        avg_confidence = sum(h.confidence for h in hops) / max(len(hops), 1)

        return LLMResponse(
            provider=ProviderType.MOCK,
            model=self.model_name,
            question=question,
            reasoning_hops=hops,
            final_answer=answer,
            raw_response=f"<mock_response seed={seed}>{answer}</mock_response>",
            confidence=round(avg_confidence, 3),
            token_count_input=input_tokens,
            token_count_output=output_tokens,
            cost_usd=0.0,
            latency_ms=round(latency_ms, 2),
            structured_evidence={
                "source_count": len(hops) * 2,
                "domain": "general_research",
            },
        )

    async def stream(
        self, question: str, context: str = ""
    ) -> AsyncGenerator[LLMStreamChunk, None]:
        """Stream chunks deterministically."""
        full_res = await self.generate(question, context)

        # Stream reasoning hops
        for hop in full_res.reasoning_hops:
            await asyncio.sleep(0.02)
            yield LLMStreamChunk(
                chunk_type="reasoning_hop",
                content=hop.statement,
                hop=hop,
            )

        # Stream final answer
        for word in full_res.final_answer.split():
            await asyncio.sleep(0.01)
            yield LLMStreamChunk(
                chunk_type="answer",
                content=word + " ",
            )

        yield LLMStreamChunk(
            chunk_type="done",
            content="",
            metadata={"total_hops": len(full_res.reasoning_hops)},
        )

    async def stream_generate(
        self, question: str, context: str = ""
    ) -> AsyncGenerator[LLMStreamChunk, None]:
        async for chunk in self.stream(question, context):
            yield chunk

    async def health_check(self) -> bool:
        """Verify mock provider connectivity."""
        return True

    async def get_embedding(self, text: str) -> list[float]:
        """Generate deterministic pseudo-embedding."""
        seed = self._seed_from_question(text)
        return self._generate_embedding(text, seed)
