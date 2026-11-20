"""Semantic Finding Deduplication via Text Embeddings and Similarity Clustering (Issue #59)."""

import math
import re
import time
import zlib
from typing import Dict, List, Optional, Set, Tuple

from app.core.logging import logger
from app.review_engine.schemas import EngineFinding

STOP_WORDS: Set[str] = {
    "a", "an", "the", "in", "is", "at", "of", "on", "and", "or", "for", "with",
    "by", "to", "from", "as", "this", "that", "it", "be", "are", "was", "were",
}


class LightweightEmbeddingEngine:
    """Computes fast, deterministic dense token/n-gram embedding vectors in pure Python without heavyweight dependencies."""

    @classmethod
    def compute_embedding(cls, text: str, dimensions: int = 256) -> List[float]:
        """Generate a normalized fixed-dimension hash embedding vector using deterministic CRC32."""
        if not text:
            return [0.0] * dimensions

        cleaned = text.lower()
        words = [w for w in re.findall(r"\b[a-z0-9_]{2,}\b", cleaned) if w not in STOP_WORDS]
        if not words:
            return [0.0] * dimensions

        bigrams = [f"{words[i]}_{words[i+1]}" for i in range(len(words) - 1)]
        tokens = words + bigrams

        # Frequency count with deterministic CRC32 hash
        counts: Dict[int, float] = {}
        for token in tokens:
            h = zlib.crc32(token.encode("utf-8")) % dimensions
            counts[h] = counts.get(h, 0.0) + 1.0

        # L2 normalize
        magnitude = math.sqrt(sum(v * v for v in counts.values()))
        if magnitude == 0.0:
            return [0.0] * dimensions

        vector = [0.0] * dimensions
        for idx, val in counts.items():
            vector[idx] = val / magnitude
        return vector

    @staticmethod
    def cosine_similarity(v1: List[float], v2: List[float]) -> float:
        """Compute cosine similarity between two normalized vectors."""
        if len(v1) != len(v2):
            return 0.0
        dot_product = sum(a * b for a, b in zip(v1, v2))  # noqa: B905
        return max(0.0, min(1.0, dot_product))


class SemanticDeduplicator:
    """Clusters and consolidates semantically identical code review findings."""

    SIMILARITY_THRESHOLD = 0.70
    MAX_LINE_DISTANCE = 4

    def __init__(self, similarity_threshold: float = 0.70):
        self.similarity_threshold = similarity_threshold

    @classmethod
    def are_semantically_similar(
        cls,
        f1: EngineFinding,
        f2: EngineFinding,
        threshold: Optional[float] = None,
    ) -> Tuple[bool, float]:
        """Determine if two findings from the same file reference the same underlying issue."""
        if f1.file_path != f2.file_path:
            return False, 0.0

        # Check line window proximity or overlap
        overlap = max(0, min(f1.line_end, f2.line_end) - max(f1.line_start, f2.line_start) + 1)
        line_distance = abs(f1.line_start - f2.line_start)
        if overlap == 0 and line_distance > cls.MAX_LINE_DISTANCE:
            return False, 0.0

        target_threshold = threshold or cls.SIMILARITY_THRESHOLD

        # Exact category match check
        cat1 = f1.category.value if hasattr(f1.category, "value") else str(f1.category)
        cat2 = f2.category.value if hasattr(f2.category, "value") else str(f2.category)

        # Build compound semantic text for each finding
        text1 = f"{f1.title} {f1.description} {f1.technical_evidence or ''}"
        text2 = f"{f2.title} {f2.description} {f2.technical_evidence or ''}"

        vec1 = LightweightEmbeddingEngine.compute_embedding(text1)
        vec2 = LightweightEmbeddingEngine.compute_embedding(text2)

        sim = LightweightEmbeddingEngine.cosine_similarity(vec1, vec2)

        # Give slight bonus if category matches
        if cat1 == cat2:
            sim = min(1.0, sim + 0.10)

        # Give slight bonus if line overlap > 0
        if overlap > 0:
            sim = min(1.0, sim + 0.08)

        is_similar = sim >= target_threshold
        return is_similar, sim

    def deduplicate(self, findings: List[EngineFinding]) -> List[EngineFinding]:
        """Cluster and deduplicate findings using embedding similarity clustering."""
        if not findings:
            return []

        start_time = time.perf_counter()

        # Group findings by file_path
        by_file: Dict[str, List[EngineFinding]] = {}
        for f in findings:
            fp = f.file_path.strip().replace("\\", "/").lower()
            by_file.setdefault(fp, []).append(f)

        deduplicated: List[EngineFinding] = []

        for _, file_findings in by_file.items():
            clusters: List[List[EngineFinding]] = []

            for finding in file_findings:
                matched_cluster = None
                for cluster in clusters:
                    # Compare with existing findings in this cluster
                    for member in cluster:
                        is_sim, _ = self.are_semantically_similar(finding, member, self.similarity_threshold)
                        if is_sim:
                            matched_cluster = cluster
                            break
                    if matched_cluster:
                        break

                if matched_cluster is not None:
                    matched_cluster.append(finding)
                else:
                    clusters.append([finding])

            # Merge each cluster into a single consolidated EngineFinding
            for cluster in clusters:
                if len(cluster) == 1:
                    deduplicated.append(cluster[0])
                else:
                    merged = self._merge_cluster(cluster)
                    deduplicated.append(merged)

        duration_ms = int((time.perf_counter() - start_time) * 1000)
        logger.info(
            f"Semantic deduplication reduced {len(findings)} findings to {len(deduplicated)} "
            f"in {duration_ms}ms"
        )
        return deduplicated

    def _merge_cluster(self, cluster: List[EngineFinding]) -> EngineFinding:
        """Merge a cluster of similar findings into a single consolidated finding."""
        # Sort by confidence score descending
        sorted_cluster = sorted(cluster, key=lambda f: f.confidence_score, reverse=True)
        primary = sorted_cluster[0]

        sources = list(dict.fromkeys(f.source for f in cluster if f.source))
        source_label = " + ".join(sources) if len(sources) > 1 else primary.source

        # Severities: prefer higher severity
        severity_order = ["critical", "high", "medium", "low", "info"]
        highest_sev = primary.severity
        for item in sorted_cluster:
            s_val = item.severity.value if hasattr(item.severity, "value") else str(item.severity)
            p_val = highest_sev.value if hasattr(highest_sev, "value") else str(highest_sev)
            if severity_order.index(s_val) < severity_order.index(p_val):
                highest_sev = item.severity

        # Line span
        min_line = min(f.line_start for f in cluster)
        max_line = max(f.line_end for f in cluster)

        # Average confidence with agreement bonus
        avg_conf = sum(f.confidence_score for f in cluster) / len(cluster)
        confidence = min(0.99, avg_conf + (0.05 * (len(cluster) - 1)))

        # Attribution agreement header
        agreement_note = f"**Consensus Agreement ({len(cluster)} signals):** Verified across {', '.join(sources)}.\n\n"
        enhanced_desc = agreement_note + primary.description

        # Best remediation
        best_remediation = next(
            (f.suggested_remediation for f in sorted_cluster if f.suggested_remediation),
            primary.suggested_remediation,
        )
        best_snippet = next(
            (f.remediation_snippet for f in sorted_cluster if f.remediation_snippet),
            primary.remediation_snippet,
        )

        return EngineFinding(
            finding_id=primary.finding_id,
            category=primary.category,
            security_category=primary.security_category,
            severity=highest_sev,
            file_path=primary.file_path,
            line_start=min_line,
            line_end=max_line,
            title=primary.title,
            description=enhanced_desc,
            technical_evidence=primary.technical_evidence,
            potential_impact=primary.potential_impact,
            suggested_remediation=best_remediation,
            confidence_score=round(confidence, 2),
            remediation_snippet=best_snippet,
            rule_id=primary.rule_id,
            source=source_label,
            validation_status=primary.validation_status,
        )
