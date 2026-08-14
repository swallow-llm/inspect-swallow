# BrowseComp: A Simple Yet Challenging Benchmark for Browsing Agents

[BrowseComp](https://arxiv.org/pdf/2504.12516) ("Browsing Competition") is a benchmark for evaluating agents' ability to browse the web. The benchmark consists of questions that are very challenging to solve without access to a browser.  
This eval extends the [default inspect_evals/browsecomp](https://ukgovernmentbeis.github.io/inspect_evals/evals/browse_comp/) implementation by fully leveraging [Tavily APIs](https://www.tavily.com/).

Task ID: `inspect_swallow/browse_comp`

## Difference from default implementation

We extended / enhanced BrowseComp implementation as follows: 
* Fully-fledged support for [Tavily Search API](https://docs.tavily.com/documentation/api-reference/) parameters. E.g., `include_answer: false`
* Added `tavily_extract()` web page content extraction tool, using [Tavily Extract API](https://docs.tavily.com/documentation/api-reference/) as an effective alternative to the built-in [`web_browser()`](https://inspect.aisi.org.uk/tools-standard.html) tool. It supports PDF content extraction and is resistant to anti-bot blocks targeting headless browser crawlers. The tool has fully-fledged support for Tavily Extract API parameters.
* Optimized [Tavily APIs](https://docs.tavily.com/documentation/api-reference/) usage based on the [best practices guide](https://docs.tavily.com/documentation/best-practices/best-practices-search): automatic exact-match detection, search query best practices, and extraction format.
* Removed Docker sandbox dependency when the built-in `web_browser()` tool is disabled.
* Removed `solver` parameter; use `search_providers` / `browsing_providers` for customization instead.
* Added GenerateConfig support for the scorer model (e.g., `reasoning_effort`).
* Adjusted scorer prompt to focus on semantic equivalence rather than exact match.
* Added `CompactionEdit` to the browsing agent to prevent context overflow on long research tasks.
* Improved API error handling: network errors and HTTP errors from Tavily APIs are caught and returned as tool errors rather than crashing the sample.

## Target Models

This benchmark assumes models that have 1) a context length of at least 32k tokens, and 2) basic tool-use skills.

## Usage

### Installation

Refer to the package README.

### Default configurations

Default web surfing configuration of this benchmark is as follows: 

* Web Search: 1) OpenAI API built-in web search 2) Tavily Search API
* Web Browsing: Tavily Extract API only. Built-in web_browser() tool is disabled.
* Sandbox: disabled

We also recommend highly capable and low-cost OpenAI models such as GPT-5.4-mini for scoring answers.

### Running evaluations

We recommend using Tavily API for web surfing and OpenAI API for scoring answers. Please create a `.env` configuration file in your working directory that defines the required environment variables along with your API keys. For example:

```bash
TAVILY_API_KEY=<tavily-api-key>
OPENAI_API_KEY=<openai-api-key>
```

Now you can start evaluating models.

```bash
uv run inspect eval inspect_swallow/browse_comp --model openai/gpt-5.4
```

You can also import tasks as normal Python objects and run them from python:

```python
from inspect_ai import eval
from inspect_swallow.browse_comp import browse_comp
eval(browse_comp)
```



## Parameters

### Task config

You can fully control the web surfing tools.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `with_browsing` | `bool` | `False` | Enable the web surfing agent (search and browse) |
| `scorer_model` | `str \| dict \| Model \| None` | `None` (eval model) | Model used to score answers (see [Scorer model](#scorer-model)) |
| `sandbox` | `str \| tuple \| None` | auto | Sandbox environment; auto-set to Docker when `web_browser` is enabled |
| `search_providers` | `str \| dict \| list \| None` | `["openai", {"tavily": {"include_answer": false}}]` | Web search tools config (see [search_providers](#search_providers)) |
| `browsing_providers` | `dict \| None` | `{"tavily": {"format": "text", "extract_depth": "advanced"}}` | Web browsing tools config (see [browsing_providers](#browsing_providers)) |

### search_providers

Controls which backends `web_search` uses. The default tries providers in priority order until one succeeds:

```python
["openai", {"tavily": {"include_answer": False}}]
```

You can override this via the CLI or Python:

```bash
# Single provider
uv run inspect eval inspect_swallow/browse_comp --with-browsing \
  -T search_providers=tavily

# Single provider with options
uv run inspect eval inspect_swallow/browse_comp --with-browsing \
  -T 'search_providers={"tavily": {"search_depth": "advanced", "include_answer": false}}'

# Multiple providers (tried in order)
uv run inspect eval inspect_swallow/browse_comp --with-browsing \
  -T 'search_providers=["openai", "tavily"]'
```

When using `tavily` as a provider, Tavily Search API parameters can be fully configured. 

### browsing_providers

Controls which web page content browsing tools are available. Configured as a dict with the following keys:

| Key | Type | Default | Description |
|---|---|---|---|
| `tavily` | `dict \| true \| false` | `{"format": "text","extract_depth": "advanced"}` | Enable `tavily_extract` with options; `false` to disable |
| `web_browser` | `bool` | `false` | Enable headless Chromium browser; requires a Docker sandbox |

The sandbox is auto-configured: Docker is only enabled when `web_browser: true`. `tavily_extract` alone does not require a sandbox.

> [!Note] 
> When enabling `web_browser`, we recommend explicitly specifying the sandbox at the root level of your YAML config:
> ```yaml
> task:
>   task: inspect_swallow/browse_comp
>   args:
>     with_browsing: true
>     browsing_providers:
>       web_browser: true
>
> sandbox: daytona
> ```

```bash
# Default: tavily_extract only (no sandbox required)
uv run inspect eval inspect_swallow/browse_comp --with-browsing \
  -T 'browsing_providers={"tavily": {"extract_depth": "advanced"}}'

# web_browser only (Docker sandbox auto-enabled)
uv run inspect eval inspect_swallow/browse_comp --with-browsing \
  -T 'browsing_providers={"tavily": false, "web_browser": true}'

# Both tools: tavily_extract for static pages, web_browser for interactive pages
uv run inspect eval inspect_swallow/browse_comp --with-browsing \
  -T 'browsing_providers={"tavily": {}, "web_browser": true}'
```

When using `tavily` as a provider, Tavily Extract API parameters can be fully configured. 

## Scorer model

The scorer model judges whether the agent's answer is semantically equivalent to the ground truth. By default it uses the same model as the eval (`--model`). We recommend a capable, low-cost model such as `openai/gpt-4o-mini`.

```bash
# Use a different model for scoring
uv run inspect eval inspect_swallow/browse_comp \
  -T scorer_model=openai/gpt-4o-mini

# Pass GenerateConfig options alongside the model
uv run inspect eval inspect_swallow/browse_comp \
  -T 'scorer_model={"openai/gpt-4o-mini": {"reasoning_effort": "medium"}}'
```

## Dataset

The dataset is exactly the same as in the official implementation.  
Refer to the [inspect_evals/browse_comp](https://ukgovernmentbeis.github.io/inspect_evals/evals/browse_comp/) for details.

## Scoring

Scoring is done by an LLM that determines whether the produced answer is semantically equivalent to the target answer.
Refer to the [inspect_evals/browse_comp](https://ukgovernmentbeis.github.io/inspect_evals/evals/browse_comp/) for details.

## Evaluation Report

**To Be Updated.**

The original authors evaluated the BrowseComp dataset (1266 samples) on the following models: gpt-4o, gpt-4o w/ browsing, gpt-4.5, o1, and deep research.
At the [current pricing](https://openai.com/api/pricing/) as of May 21st, 2025, running the eval for the lowest performing model, gpt-4o, costs about $20.
Back-of-the-envelope calculations for o1 put the cost of this eval at around $350-400 making it prohibitively expensive for self-funding.

The following table shows the results produced by this eval vs the results from the original authors:

|          | Model              | Accuracy (%) | Calibration Error (%) | Comment                                                                     |
| -------- | ------------------ | ------------ | --------------------- | --------------------------------------------------------------------------- |
| _Theirs_ | gpt-4o             | 0.6%         | 69%                   | No browsing                                                                 |
| _Ours_   | gpt-4o             | 0.9% (+0.3%) | 56%  (-13%)           | No browsing                                                                 |
| -------- | ------------------ | ------------ | --------------------- | --------------------------------------------------------------------------- |
| _Theirs_ | gpt-4o w/ browsing | 1.9%         | 82%                   |                                                                             |
| _Ours_   | gpt-4o w/ browsing | 2.5% (+0.6%) | 80% (-2%)             | Evaluated on first 276 samples (22%). Using OpenAI's built-in browsing tool |
| -------- | ------------------ | ------------ | --------------------- | --------------------------------------------------------------------------- |
| _Theirs_ | o1                 | 9.9%         | 65%                   |                                                                             |
| _Ours_   | o1                 | 10% (+0.1%)  | 48%  (-17%)           | Only evaluated on first 100 samples                                         |
| -------- | ------------------ | ------------ | --------------------- | --------------------------------------------------------------------------- |

## Evaluation Report (with web browsing)
|model|web search tool|web browsing tool|num samples|accuracy|accuracy (official)|
|---|---|---|---|---|---|
|vllm/Qwen/Qwen3.5-27B|tavily w/o AI answer (search_depth: advanced)|tavily extract API|50|50.0|61.0|
|	vllm/nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16|tavily w/o AI answer (search_depth: advanced)|tavily extract API|50|40.0|31.3|
|openai/GPT-5.4|tavily w/o AI answer (search_depth: advanced)|	tavily extract API|50| 68.0 | 82.7 |
|openrouter/openai/gpt-oss-120b	|	tavily w/o AI answer (search_depth: advanced)	|tavily extract API|	50	|26.0	|	39.5|

## Changelog

### [3-A] - 2026-06-29

- Forked from [inspect_evals/browse_comp](https://ukgovernmentbeis.github.io/inspect_evals/evals/browse_comp/).  
- Enhanced web surfing tools by optimizing to Tavily APIs. Refer to the "Difference from default implementation" for details.

### [2-A] - 2026-02-16

- Migrate version to new scheme. See [#907](https://github.com/UKGovernmentBEIS/inspect_evals/pull/907).

### [1.1.0] - 2025-12-10

See [Issue 709](https://github.com/UKGovernmentBEIS/inspect_evals/issues/709)

#### Score structure updated for epoch compatibility

The scorer now returns a dictionary in `Score.value` containing both the correctness score and confidence value. This change ensures correct metric calculation when running evaluations with multiple epochs (`--epochs`).

#### Metric name change

- `accuracy` → `browse_comp_accuracy`
