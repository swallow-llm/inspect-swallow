# BrowseComp: A Simple Yet Challenging Benchmark for Browsing Agents

[BrowseComp](https://arxiv.org/pdf/2504.12516) ("Browsing Competition") is a benchmark for evaluating agents' ability to browse the web. The benchmark consists of questions that are very challenging to solve without access to a browser.  
This eval extends the [default inspect_evals/browsecomp](https://ukgovernmentbeis.github.io/inspect_evals/evals/browse_comp/) implementation by fully leveraging [Tavily APIs](https://www.tavily.com/).

Task ID: `inspect_swallow/browse_comp`

## Difference from default implementation

We extended / enhanced BrowseComp implementation as follows: 
* Fully-fledged support for [Tavily API](https://docs.tavily.com/documentation/api-reference/) parameters. E.g., `include_answer: false`
* Added `tavily_extract()` web page content extraction tool, using [Tavily Extract API](https://docs.tavily.com/documentation/api-reference/) as an effective alternative to the built-in [`web_browser()`](https://inspect.aisi.org.uk/tools-standard.html) tool. It supports PDF content extraction and is resistant to anti-bot blocks targeting headless browser crawlers. The tool has fully-fledged support for Tavily Extract API parameters.
* Optimized [Tavily APIs](https://docs.tavily.com/documentation/api-reference/) usage based on the [best practices guide](https://docs.tavily.com/documentation/best-practices/best-practices-search): automatic exact-match detection, search query best practices, and extraction format.
* Removed Docker sandbox dependency when the built-in `web_browser()` tool is disabled.
* Removed `solver` parameter; use `search_providers` / `browsing_providers` for customization instead.
* Added GenerateConfig support for the scorer model (e.g., `reasoning_effort`).
* Adjusted scorer prompt to focus on semantic equivalence rather than exact match.
* Added `CompactionEdit` to the browsing agent to prevent context overflow on long research tasks.
* Added experimental `accept_plain_text_answer` option for models that answer in plain text instead of calling `submit()`.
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
| `accept_plain_text_answer` | `bool` | `False` | Experimental: Also end the browsing agent when the model replies with a plain-text final answer (`Exact Answer: ...`) instead of calling `submit()` |
| `exclude_leak_domains` | `bool \| list[str]` | `False` | Tavily only: block domains hosting leaked answers (see [exclude_leak_domains](#exclude_leak_domains)) |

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

### exclude_leak_domains

Copies of the BrowseComp answers are hosted on sites such as Hugging Face and GitHub. Set `exclude_leak_domains: true` to block the default domains listed in `DEFAULT_LEAK_DOMAINS`, or pass your own list. Subdomains are blocked too.

This works with Tavily only: the domains are appended to `exclude_domains` of Tavily Search, and `tavily_extract` refuses URLs on them. Other search providers (e.g. `openai`) and `web_browser` are not filtered; a warning is logged when they are enabled.

```bash
uv run inspect eval inspect_swallow/browse_comp --with-browsing \
  -T search_providers=tavily -T exclude_leak_domains=true
```

## Scorer model

The scorer model judges whether the agent's answer is semantically equivalent to the ground truth. By default it uses the same model as the eval (`--model`). We recommend a capable, low-cost model such as `openai/gpt-5.4-mini`.

```bash
# Use a different model for scoring
uv run inspect eval inspect_swallow/browse_comp \
  -T 'scorer_model={"openai/gpt-5.4-mini": {"reasoning_effort": "medium"}}'
```

## Dataset

The dataset is exactly the same as in the official implementation.  
Refer to the [inspect_evals/browse_comp](https://ukgovernmentbeis.github.io/inspect_evals/evals/browse_comp/) for details.

## Scoring

Scoring is done by an LLM that determines whether the produced answer is semantically equivalent to the target answer.
Refer to the [inspect_evals/browse_comp](https://ukgovernmentbeis.github.io/inspect_evals/evals/browse_comp/) for details.

## Evaluation Report

The table below reports our results on this benchmark version `3-B`, using the Tavily APIs for web surfing.
Our scores differ by roughly 10–15 points from those reported by the model developers or in prior work. We suspect the main cause is the difference in the search backend, i.e. the quality of the search results.

|model|reasoning|web search|web browsing|num. samples|accuracy (ours)|accuracy (official)|diff|
|---|---|---|---|---|---|---|---|
|vllm/Qwen/Qwen3.5-27B|on|Tavily Search|Tavily Extract|50|50.0|61.0 [1]|-11.0|
|vllm/nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16|on|Tavily Search|Tavily Extract|50|40.0|31.3 [2]|+8.7|
|openai/GPT-5.4|medium|Tavily Search|Tavily Extract|50|68.0|82.7 [3]|-14.7|
|openrouter/openai/gpt-oss-120b|medium|Tavily Search|Tavily Extract|50|26.0|39.5 [4]|-13.5|

[1] Qwen3.5-27B Model card. https://huggingface.co/Qwen/Qwen3.5-27B  
[2] NVIDIA-Nemotron-3-Super-120B Model card. https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16  
[3] Introducing GPT-5.4. https://openai.com/index/introducing-gpt-5-4/  
[4] Feng et al., AgentSwing: Adaptive Parallel Context Management Routing for Long-Horizon Web Agents. [arXiv](https://arxiv.org/abs/2603.27490)

We used GPT-5.4-mini (medium reasoning effort) as the scorer and set the message limit to 300.
The Tavily API settings were as follows:

* Tavily Search API: `search_depth: advanced`, `max_results: 5`, `include_answer: false`
* Tavily Extract API: `extract_depth: advanced`, `format: text`

We also confirmed that API parameters other than `search_depth` and `extract_depth` (e.g., `topic`, `country`, `include_domains`) have a relatively minor impact on the benchmark scores.

### Comparison with the upstream implementation

The table below compares this eval with the upstream [inspect_evals/browse_comp](https://ukgovernmentbeis.github.io/inspect_evals/evals/browse_comp/) (version 2-A) on the same models. Upstream exposes no configuration for its web surfing tools.

|task id|model|reasoning|web search|web browsing|num. samples|accuracy|
|---|---|---|---|---|---|---|
|inspect_swallow/browse_comp|vllm/Qwen/Qwen3.5-27B|on|Tavily Search|Tavily Extract|50|50.0|
|inspect_evals/browse_comp|vllm/Qwen/Qwen3.5-27B|on|Tavily Search + AI answer|web_browser|100|12.0|
|inspect_swallow/browse_comp|vllm/nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16|on|Tavily Search|Tavily Extract|50|40.0|
|inspect_evals/browse_comp|openrouter/nvidia/nemotron-3-super-120b-a12b|on|Tavily Search + AI answer|web_browser|100|9.0|
|inspect_swallow/browse_comp|openai/GPT-5.4|medium|Tavily Search|Tavily Extract|50|68.0|
|inspect_evals/browse_comp|openai/GPT-5.4|medium|Tavily Search + AI answer|web_browser|200|26.0|

Note that this is not an apples-to-apples comparison: the sample counts, the inference provider, and the judge prompt all differ.
Even so, the scores are substantially higher with our implementation. We do not claim that our scores are the correct ones, but we believe the following differences let the score reflect the model's own capability more directly.

* The model reads search results, not an answer: upstream returns the Tavily-generated answer, and inaccuracies in that answer sometimes lead the model to an incorrect final answer. Ours returns the search results themselves (title, URL, and snippet).
* Retrieval failures: upstream browses with the built-in [`web_browser()`](https://inspect.aisi.org.uk/tools-standard.html#sec-web-browser) tool, which is often blocked by websites and cannot read PDFs. Ours uses the Tavily Extract API, which is more robust in these respects.

## Changelog

### [3-C] - 2026-10-22
- Added `exclude_leak_domains` to block domains hosting leaked answers. Disabled by default.
- Added `accept_plain_text_answer` option.

### [3-B] - 2026-06-29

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
