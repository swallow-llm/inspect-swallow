from typing import Any, Callable, Mapping, cast

from inspect_ai.model import Model, get_model
from inspect_ai.scorer import Score, Scorer, Target, Value, accuracy, scorer, stderr
from inspect_ai.solver import TaskState
from inspect_ai.tool import ToolDef, ToolFunction, ToolParam, ToolParams
from pydantic import TypeAdapter, ValidationError


def _validated_schema_payload(
    payload: dict[str, Any],
    response_schema: type[Any],
) -> dict[str, Any]:
    try:
        validated = TypeAdapter(response_schema).validate_python(payload)
    except ValidationError as ex:
        raise RuntimeError(f"Grader response failed schema validation: {ex}") from ex

    if isinstance(validated, dict):
        return validated

    if hasattr(validated, "model_dump"):
        return cast(dict[str, Any], validated.model_dump())

    raise RuntimeError(
        "Grader response schema validation must return a dict-like object"
    )


def _inline_schema_refs(schema: dict[str, Any]) -> dict[str, Any]:
    """Resolve ``$ref`` entries against ``$defs`` so nested schemas survive.

    ``ToolParam`` has no ``$ref`` field, so a schema generated from a nested
    model would silently lose its item structure (``{"items": {}}``) and the
    grader model would be told the field accepts anything.
    """
    defs = schema.get("$defs", {})

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                name = node["$ref"].rsplit("/", 1)[-1]
                return walk(dict(defs[name]))
            return {k: walk(v) for k, v in node.items() if k not in ("$defs", "title")}
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    return cast(
        dict[str, Any], walk({k: v for k, v in schema.items() if k != "$defs"})
    )

@scorer(metrics=[accuracy(), stderr()])
def schema_tool_graded_scorer(
    template: str,
    response_schema: type[Any],
    grade_map: Mapping[str, Value] | None = None,
    instructions: str | None = None,
    grade_field: str = "grade",
    explanation_field: str | None = "explanation",
    prompt_vars: Callable[[TaskState, Target], Mapping[str, Any]] | None = None,
    normalize_grade: Callable[[str], str] | None = None,
    score_from_payload: Callable[[dict[str, Any]], Score] | None = None,
    model: str | Model | None = None,
    model_role: str | None = "grader",
) -> Scorer:
    """Tool-calling scorer with schema-validated grader payloads.

    This scorer is inspired by ``model_graded_fact`` (model-graded response),
    but requires the grader model to return a structured payload via tool call.

    Args:
        template: Template for grading prompt. This template uses
        four variables: `question`, `criterion`, `answer`, and
        `instructions` (which is fed from the `instructions` parameter).
        response_schema: TypedDict or Pydantic model for the tool call payload.
        grade_map: Mapping of literal string grades to Inspect ``Value``s.
        Not needed when ``score_from_payload`` is provided.
        instructions: Optional grading instructions appended to the template
          or passed via the `instructions` template variable.
        grade_field: The key in the payload containing the grade.
        explanation_field: The key in the payload containing the explanation.
        prompt_vars: Optional builder for template variables.
        normalize_grade: Optional normalization function for the extracted grade.
        score_from_payload: Optional builder that turns the validated payload
        into a ``Score``. When provided it takes precedence over
        ``grade_field``/``grade_map``, which lets a grader return a structure
        that does not reduce to a single grade (e.g. a list of per-item
        verdicts).
        model: Model to use for grading. When this parameter is provided, it
        takes precedence over `model_role`.
        model_role: Named model role to use for grading (default: "grader").
        Ignored if `model` is provided. If specified and a model is bound to
        this role (e.g. via the `model_roles` argument to `eval()`), that model
        is used. If no role-bound model is available, the model being
        evaluated (the default model) is used.
    """
    score_map = dict(grade_map or {})
    normalize = normalize_grade or (lambda grade: grade.strip().upper())

    schema_dict = _inline_schema_refs(TypeAdapter(response_schema).json_schema())
    tool_description = instructions or schema_dict.get(
        "description", "Submit the graded response."
    )
    tool_params = ToolParams(
        type="object",
        properties={
            k: ToolParam(**v) for k, v in schema_dict.get("properties", {}).items()
        },
        required=schema_dict.get("required", []),
    )

    def submit(**kwargs: Any) -> None:
        """Submit the graded response."""
        pass

    grade_tool = ToolDef(
        tool=submit,
        name="submit",
        description=tool_description,
        parameters=tool_params,
    )

    async def score(state: TaskState, target: Target) -> Score:
        # Order of precedence: `model` > `model_role` > default model
        if model is not None:
            grader_model = get_model(model=model)
        elif model_role is not None:
            grader_model = get_model(role=model_role)
        else:
            grader_model = get_model()

        vars_for_template = (
            dict(prompt_vars(state, target))
            if prompt_vars is not None
            else {
                "question": state.input_text,
                "target": target.text,
                "predicted_answer": state.output.completion,
                "criterion": target.text,
                "answer": state.output.completion,
                "instructions": instructions or "",
            }
        )

        grader_prompt = template.format(**vars_for_template)

        result = await grader_model.generate(
            input=grader_prompt,
            tools=[grade_tool],
            tool_choice=ToolFunction(name="submit"),
        )

        if not result.message.tool_calls:
            raise RuntimeError("Grader model did not submit a tool call")

        raw_payload = result.message.tool_calls[0].arguments
        payload = _validated_schema_payload(raw_payload, response_schema)

        if score_from_payload is not None:
            return score_from_payload(payload)

        raw_grade = payload.get(grade_field)
        if not isinstance(raw_grade, str):
            raise RuntimeError(
                f"Grader payload must include string field '{grade_field}'"
            )

        grade = normalize(raw_grade)
        if grade not in score_map:
            expected = ", ".join(sorted(score_map.keys()))
            raise RuntimeError(
                f"Unexpected grade '{grade}'. Expected one of: {expected}"
            )

        explanation = payload.get(explanation_field) if explanation_field else None
        return Score(
            value=score_map[grade],
            answer=state.output.completion,
            explanation=explanation if isinstance(explanation, str) else None,
            metadata={
                "grader_response": grade,
                "grader_payload": payload,
            },
        )

    return score
