import logging
from functools import lru_cache

from app.core.config import settings
from app.core.llm import GigaChatClient
from app.modules.diagnostic.domain.ports import (
    DiagnosticAgentPort,
    DiagnosticSummaryPort,
    LLMProviderPort,
)
from app.modules.diagnostic.infra.giga import GigaChatDiagnosticSummarizer
from app.modules.diagnostic.infra.llm import GigaChatProvider, LlmDiagnosticAgent, YandexGPTProvider
from app.modules.diagnostic.infra.stub import StubDiagnosticAgent
from app.modules.learning.domain.ports import LearningRecommendationPort
from app.modules.learning.infra.stub import StubLearningRecommender
from app.modules.matching.domain.ports import (
    LeadEnricherPort,
    MatchingEnginePort,
    RationaleWriterPort,
    ReputationPort,
)
from app.modules.matching.infra.engine import RuleHybridEngine
from app.modules.matching.infra.llm.explain import LlmRationaleWriter
from app.modules.matching.infra.llm.extraction import (
    ExtractionCache,
    LlmLeadEnricher,
    RulesLeadEnricher,
)
from app.modules.matching.infra.stub import StubReputation
from app.modules.roadmap.domain.ports import RoadmapBuilderPort
from app.modules.roadmap.infra.stub import TemplateRoadmapBuilder

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _warn_matching_llm_without_key() -> None:
    """One loud line instead of a silent fallback to rules/templates."""
    logger.warning(
        "matching LLM is enabled (extract=%s, explain=%s) but GIGA_API_KEY is empty: "
        "the engine keeps deterministic rules and template rationales",
        settings.matching_llm_extract,
        settings.matching_llm_explain,
    )


def make_llm_provider() -> LLMProviderPort:
    if settings.llm_provider == "yandexgpt":
        return YandexGPTProvider(
            api_url=settings.yandexgpt_api_url, api_key=settings.yandexgpt_api_key
        )
    return GigaChatProvider(api_url=settings.gigachat_api_url, api_key=settings.gigachat_api_key)


def make_diagnostic_agent() -> DiagnosticAgentPort:
    if settings.diagnostic_agent_impl == "llm":
        return LlmDiagnosticAgent(make_llm_provider())
    return StubDiagnosticAgent()


def make_diagnostic_summarizer() -> DiagnosticSummaryPort:
    """Суммаризация ТЗ и технологий: без GIGA_API_KEY адаптер возвращает None."""
    return GigaChatDiagnosticSummarizer(
        GigaChatClient(
            api_key=settings.giga_api_key,
            api_url=settings.giga_api_url,
            model=settings.giga_model,
        )
    )


_EXTRACTION_CACHE = ExtractionCache()  # process-local: survives per-request engine construction


def make_matching_engine() -> MatchingEnginePort:
    if (settings.matching_llm_extract or settings.matching_llm_explain) and not (
        settings.giga_api_key
    ):
        _warn_matching_llm_without_key()
    enricher: LeadEnricherPort | None = None
    if settings.matching_llm_extract:
        enricher = LlmLeadEnricher(
            client=GigaChatClient(
                api_key=settings.giga_api_key,
                api_url=settings.giga_api_url,
                model=settings.giga_model,
            ),
            cache=_EXTRACTION_CACHE,
            model=settings.giga_model,
            fallback=RulesLeadEnricher(),
        )
    rationale_writer: RationaleWriterPort | None = None
    if settings.matching_llm_explain:
        rationale_writer = LlmRationaleWriter(
            client=GigaChatClient(
                api_key=settings.giga_api_key,
                api_url=settings.giga_api_url,
                model=settings.giga_model,
            ),
            model=settings.giga_model,
        )
    return RuleHybridEngine(enricher=enricher, rationale_writer=rationale_writer)


def make_reputation() -> ReputationPort:
    return StubReputation()


def make_roadmap_builder() -> RoadmapBuilderPort:
    return TemplateRoadmapBuilder()


def make_learning_recommender() -> LearningRecommendationPort:
    return StubLearningRecommender()
