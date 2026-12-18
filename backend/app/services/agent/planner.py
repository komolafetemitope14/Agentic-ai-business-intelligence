import json

from time import perf_counter

from pydantic import ValidationError

from backend.app.prompts.agent_planning import (
    AGENT_PLANNING_PROMPT_VERSION,
    AGENT_PLANNING_SYSTEM_PROMPT,
)

from backend.app.schemas.analysis import (
    AnalysisRequest,
)

from backend.app.schemas.agent_planning import (
    AgentPlanningResult,
    PlanningCandidate,
    PlanningMetadata,
)

from backend.app.schemas.agent_workflow import (
    AgentPlan,
)

from backend.app.services.agent.tool_registry import (
    ToolInputError,
    ToolRegistry,
)

from backend.app.services.llm.base import (
    LLMProvider,
)


class AgentPlanningError(Exception):
    """Represent a controlled planning failure."""

    def __init__(
        self,
        code: str,
        message: str,
    ) -> None:

        self.code = code

        super().__init__(message)


class AgentPlanner:
    """Generate and validate analytical execution plans."""

    MAX_RESPONSE_CHARACTERS = 24000

    MAX_PROMPT_CHARACTERS = 60000

    def __init__(
        self,
        provider: LLMProvider,
        registry: ToolRegistry,
        *,
        allow_external_ai: bool = False,
        allow_knowledge: bool = False,
        allow_ai_analysis: bool = True,
    ) -> None:

        self._provider = provider

        self._registry = registry

        self._allow_external_ai = (
            allow_external_ai
        )

        self._allow_knowledge = (
            allow_knowledge
        )

        self._allow_ai_analysis = (
            allow_ai_analysis
        )

    def _available_tools(self):

        return tuple(
            tool
            for tool in self._registry.list_tools()
            if not (
                (
                    tool.name
                    == "retrieve_business_knowledge"
                    and not self._allow_knowledge
                )
                or (
                    tool.name == "analyze_dataset"
                    and not self._allow_ai_analysis
                )
            )
        )

    @staticmethod
    def _reject_duplicate_keys(pairs):

        result = {}

        for key, value in pairs:

            if key in result:

                raise ValueError(
                    "Duplicate JSON keys."
                )

            result[key] = value

        return result

    @staticmethod
    def _reject_constant(value):

        raise ValueError(
            "Invalid JSON constant."
        )

    def _parse_candidate(
        self,
        content: str,
    ) -> PlanningCandidate:

        try:

            if (
                not isinstance(content, str)
                or not content.strip()
                or len(content)
                > self.MAX_RESPONSE_CHARACTERS
            ):

                raise ValueError(
                    "Invalid planning response."
                )

            payload = json.loads(
                content,
                object_pairs_hook=(
                    self._reject_duplicate_keys
                ),
                parse_constant=(
                    self._reject_constant
                ),
            )

            return PlanningCandidate.model_validate(
                payload
            )

        except (
            ValueError,
            TypeError,
            ValidationError,
            RecursionError,
        ):

            raise AgentPlanningError(
                "invalid_plan",
                "The AI returned an invalid execution plan.",
            ) from None

    def _validate_plan(
        self,
        objective: str,
        candidate: PlanningCandidate,
        available_names: set[str],
    ) -> AgentPlan:

        seen = set()

        try:

            plan = AgentPlan(
                objective=objective,
                steps=tuple(candidate.steps),
            )

            for step in plan.steps:

                if (
                    step.tool_name
                    not in available_names
                ):

                    raise ValueError(
                        "Tool is not available."
                    )

                arguments = (
                    self._registry.validate_arguments(
                        step.tool_name,
                        step.arguments,
                    )
                )

                if (
                    step.tool_name == "analyze_dataset"
                    and not self._allow_knowledge
                    and getattr(
                        arguments,
                        "use_knowledge",
                        False,
                    )
                ):

                    raise ValueError(
                        "Business knowledge is disabled."
                    )

                signature = (
                    step.tool_name,
                    json.dumps(
                        arguments.model_dump(
                            mode="json"
                        ),
                        sort_keys=True,
                        allow_nan=False,
                    ),
                )

                if signature in seen:

                    raise ValueError(
                        "Duplicate tool execution."
                    )

                seen.add(signature)

            return plan

        except (
            ToolInputError,
            ValidationError,
            ValueError,
            TypeError,
        ):

            raise AgentPlanningError(
                "invalid_plan",
                (
                    "The generated plan contains invalid "
                    "or unauthorized tool requests."
                ),
            ) from None

    def plan(
        self,
        objective: str,
    ) -> AgentPlanningResult:

        started = perf_counter()

        if not self._allow_external_ai:

            raise AgentPlanningError(
                "external_ai_disabled",
                "External AI planning is not authorized.",
            )

        try:

            objective = AnalysisRequest(
                question=objective
            ).question

        except ValidationError:

            raise AgentPlanningError(
                "invalid_objective",
                "The business objective is invalid.",
            ) from None

        schema_result = self._registry.execute(
            "inspect_dataset_schema",
            {},
        )

        if (
            schema_result.status != "success"
            or schema_result.data is None
        ):

            raise AgentPlanningError(
                "schema_unavailable",
                "Unable to inspect the active dataset.",
            )

        available_tools = self._available_tools()

        available_names = {
            tool.name
            for tool in available_tools
        }

        prompt = json.dumps(
            {
                "objective": objective,
                "dataset_schema": (
                    schema_result.data.get("schema")
                ),
                "available_tools": [
                    tool.model_dump(
                        mode="json"
                    )
                    for tool in available_tools
                ],
                "knowledge_enabled": (
                    self._allow_knowledge
                ),
                "ai_analysis_enabled": (
                    self._allow_ai_analysis
                ),
            },
            ensure_ascii=False,
            allow_nan=False,
        )

        prompt_characters = (
            len(prompt)
            + len(AGENT_PLANNING_SYSTEM_PROMPT)
        )

        if (
            prompt_characters
            > self.MAX_PROMPT_CHARACTERS
        ):

            raise AgentPlanningError(
                "prompt_too_large",
                "The planning context is too large.",
            )

        try:

            response = self._provider.generate(
                prompt=prompt,
                system_prompt=(
                    AGENT_PLANNING_SYSTEM_PROMPT
                ),
            )

        except Exception:

            raise AgentPlanningError(
                "provider_error",
                "The AI planning request failed.",
            ) from None

        candidate = self._parse_candidate(
            response.content
        )

        plan = None

        if candidate.status == "ready":

            plan = self._validate_plan(
                objective,
                candidate,
                available_names,
            )

        return AgentPlanningResult(
            status=candidate.status,
            message=candidate.message,
            plan=plan,
            metadata=PlanningMetadata(
                provider=response.provider,
                model=response.model,
                input_tokens=response.input_tokens,
                output_tokens=response.output_tokens,
                total_tokens=response.total_tokens,
                prompt_version=(
                    AGENT_PLANNING_PROMPT_VERSION
                ),
                prompt_characters=(
                    prompt_characters
                ),
                latency_ms=round(
                    (perf_counter() - started) * 1000,
                    3,
                ),
            ),
        )
