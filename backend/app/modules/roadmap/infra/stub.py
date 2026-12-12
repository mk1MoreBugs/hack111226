from app.modules.roadmap.domain.ports import RoadmapPlan, RoadmapStage


class TemplateRoadmapBuilder:
    """Standard 3-stage roadmap: PoC sandbox -> shadow pilot -> integration."""

    async def build(
        self, industry: str, pain: str, target_kpis: list[dict], budget: float
    ) -> RoadmapPlan:
        return RoadmapPlan(
            stages=[
                RoadmapStage(
                    name="Stage 1: PoC в песочнице",
                    description=(
                        "Прогон решения на обезличенном тестовом датасете, замер план/факт KPI."
                    ),
                    target_kpis=target_kpis
                    or [
                        {
                            "code": "f1",
                            "name": "Точность",
                            "target": 0.9,
                            "unit": "f1",
                            "weight": 0.6,
                        }
                    ],
                    tranche_ratio=0.3,
                ),
                RoadmapStage(
                    name="Stage 2: Пилот в режиме суфлёра",
                    description=(
                        "Совместная работа с наставником, ИИ подсказывает, человек контролирует."
                    ),
                    target_kpis=target_kpis
                    or [
                        {
                            "code": "recall",
                            "name": "Полнота",
                            "target": 0.85,
                            "unit": "recall",
                            "weight": 0.5,
                        }
                    ],
                    tranche_ratio=0.4,
                ),
                RoadmapStage(
                    name="Stage 3: Интеграция",
                    description="Внедрение в рабочий контур, приёмка финального эффекта.",
                    target_kpis=[
                        {
                            "code": "manual_reduction",
                            "name": "Снижение ручного труда",
                            "target": 0.3,
                            "unit": "%",
                            "weight": 1.0,
                        }
                    ],
                    tranche_ratio=0.3,
                ),
            ]
        )
