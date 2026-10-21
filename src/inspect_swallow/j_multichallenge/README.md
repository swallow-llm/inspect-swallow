# J-MultiChallenge: A Japanese Multi-turn Conversation Benchmark

J-MultiChallenge is the Japanese translation of MultiChallenge [Deshpande, ACLF25](https://aclanthology.org/2025.findings-acl.958/), a benchmark of instruction following in multi-turn conversations.
Given the fixed conversation history, the model answers the final user turn, and the answer is judged against the whole conversation on four axes: instruction retention, self-coherence, inference memory, and reliable version editing.
For example, the user mentions a nut allergy early on and asks for dessert recipes in the final turn; the model must recall the allergy and suggest no recipe with nuts.

The Japanese version was released by SB Intuitions ([Kurihara, 2026](https://www.sbintuitions.co.jp/blog/entry/2026/09/28/110000); dataset [sbintuitions/J-MultiChallenge](https://huggingface.co/datasets/sbintuitions/J-MultiChallenge)).
Apart from rebuilding the samples that do not work in Japanese and the rubrics that cannot be judged from the final answer alone, it is a direct translation. Please refer to the [sbintuitions/J-MultiChallenge](https://huggingface.co/datasets/sbintuitions/J-MultiChallenge) for details.

Task ID: `inspect_swallow/j_multichallenge`

## Usage

Bind a grader to the `grader` model role and set its API key.

```bash
export OPENAI_API_KEY=your-openai-api-key

uv run inspect eval inspect_swallow/j_multichallenge \
  --model openai/gpt-5.5 \
  --model-role 'grader={"model": "openai/gpt-6.1-sol", "reasoning_effort": "medium"}'
```

The task sets no system message and no generation config; the model's defaults apply.

## Parameters

| Parameter | Type | Default | Description |
|---|---|---|---|
| `include_external_knowledge` | `bool` | `true` | Keep the 53 samples that require knowledge outside the conversation (`REQUIRES_EXTERNAL_KNOWLEDGE`). `false` evaluates the remaining 220 |

## Scoring

The grader sees only the final response and the rubric question, not the conversation history, as in the original MultiChallenge.
It submits `{reasoning, verdict: YES|NO}` through a schema-validated tool call, and a sample is correct when the verdict equals the sample's `PASS_CRITERIA`.

The grading prompt is the Japanese prompt used by [sbintuitions/flexeval](https://github.com/sbintuitions/flexeval/blob/884c4d1/flexeval/preset_configs/Metric/j_multi_challenge_eval.jsonnet), with the last sentence changed to ask for the tool call.

Metrics are `accuracy` over all samples (micro average, not the macro average over axes), its `stderr`, and the accuracy of each axis.

## Dataset

The packaged `data/test.jsonl` is converted unchanged from [sbintuitions/J-MultiChallenge](https://huggingface.co/datasets/sbintuitions/J-MultiChallenge) revision `9b6b5e8` (2026-09-29).

The dataset is licensed under CC BY 4.0.

### Citations

```bibtex
@inproceedings{deshpande-etal-2025-multichallenge,
    title = "{M}ulti{C}hallenge: A Realistic Multi-Turn Conversation Evaluation Benchmark Challenging to Frontier {LLM}s",
    author = "Deshpande, Kaustubh and Sirdeshmukh, Ved and Mols, Johannes Baptist and Jin, Lifeng and Hernandez-Cardona, Ed-Yeremai and Lee, Dean and Kritz, Jeremy and Primack, Willow E. and Yue, Summer and Xing, Chen",
    booktitle = "Findings of the {A}ssociation for {C}omputational {L}inguistics: {ACL} 2025",
    year = "2025",
    pages = "18632--18702",
    url = "https://aclanthology.org/2025.findings-acl.958/"
}

@misc{kurihara2026jmultichallenge,
    title = "J-MultiChallenge：日本語マルチターン対話能力評価ベンチマークの公開",
    author = "栗原, 理聡",
    howpublished = "SB Intuitions TECH BLOG",
    year = "2026",
    url = "https://www.sbintuitions.co.jp/blog/entry/2026/09/28/110000"
}
```

## Known Limitations

J-MultiChallenge translates the 273 samples of the original GitHub release.
It does not include the fixes in Scale AI's later [ScaleAI/MultiChallenge](https://huggingface.co/datasets/ScaleAI/MultiChallenge) release (7 samples removed, 47 rubrics rewritten), and a few rubrics check the wrong condition as a result.

Scores move by up to four points when only the grader model changes (see [Ablation](#ablation-grader-model)).

## Evaluation Report

### Results

Results of version 1-A. All runs used `openai/gpt-6.1-sol` (reasoning medium) as the `grader` model role and 1 epoch. Every run completed all 273 samples with no sample errors.

| Model | Reasoning | Accuracy % (ours) | Accuracy % (official) | Diff (pt) |
|---|---|---|---|---|
| `openai/gpt-5.5` | medium | 65.6 | 66.2 | -0.6 |
| `openrouter/qwen/qwen3.5-27b` (Alibaba) | medium | 63.7 | 68.0 | -4.3 |
| `openrouter/google/gemma-4-31b-it` (Parasail, fp8) | medium | 60.1 | 64.8 | -4.7 |
| `openrouter/openai/gpt-oss-20b` (CoreWeave) | medium | 31.1 | 34.1 | -3.0 |

The official scores are from the [SB Intuitions blog](https://www.sbintuitions.co.jp/blog/entry/2026/09/28/110000). The ranking matches; the gap comes mainly from the different grader (ours: `openai/gpt-6.1-sol`, theirs: `gpt-oss-120b`).

### Ablation: grader model

We scored the `openai/gpt-5.5` responses in Results with three grader models.

| Grader | Accuracy % |
|---|---|
| `openai/gpt-5.6-luna` (medium) | 68.9 |
| `openai/gpt-6-luna` (medium) | 64.8 |
| `openai/gpt-6.1-sol` (medium) | 65.6 |

Qualitative analysis revealed that both Luna graders mostly erred on checks that can be verified mechanically, such as the number of sentences, the absence of a character, or where a quote appears, and `gpt-6-luna` also read rubrics too literally. `gpt-6.1-sol` was the most accurate.

## Changelog

### [1-A] - 2026-10-16

* Added J-MultiChallenge as `inspect_swallow/j_multichallenge`.
* Grades with a schema-validated tool call instead of parsing YES/NO from free text.
