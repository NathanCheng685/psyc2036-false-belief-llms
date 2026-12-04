# Do LLMs track what a character knows? A false-belief experiment with four models

Code, materials and data for the PSYC2036 mini-experimental report "Do LLMs Track What a Character Knows, or Follow a
Simple Rule? A False-Belief Experiment with Four Models" (Yi Cheng, The University of Hong Kong, 2026).

Four LLMs (GPT-4.1, Gemini 3.5 Flash, Claude Sonnet 5 and DeepSeek V3.2) read 20 new false-belief scenarios in eight
conditions. In some conditions the character is away during the move but can still learn about it, through a glass
container or a text message; each of these has a matched control without access. Each story is followed by a belief
question, two fact questions (Now and Start) and, in four conditions, a visibility probe: 4,480 API calls in total.

## Contents

| Path | What it holds |
| --- | --- |
| `data/materials/` | Scenario slots: `scenarios_main.json` (M01 to M20) and `scenarios_pilot.json` (P1 to P4) |
| `data/raw/main/` | Every API call of the main run, one JSON line per call, and the run log (`drive.log`) |
| `data/raw/pilot1/` | First pilot (October 26; scenarios P1 and P2): six conditions, before the look conditions and the visibility probe were added |
| `data/raw/pilot2/` | Second pilot (October 27; scenarios P3 and P4): the four glass and wood conditions, with the visibility probe. Neither pilot is used in the main analysis |
| `data/raw/followup_first/` | Exploratory check on DeepSeek V3.2, added after the main results were seen |
| `utils/stimuli.py` | Sentence templates, the eight conditions and the exact question wording |
| `utils/parse.py` | Scoring rule, fixed before the pilot |
| `utils/gateway.py` | Client for the HKU ITS API gateway |
| `tools/run.py`, `tools/drive.py` | Send the prompts and save every reply; spread a run over several days |
| `tools/analyze.py` | The planned analysis |
| `report/analysis-plan-2026-10-28.md` | Analysis plan, frozen before the first call of the main run, with dated amendments |
| `report/results/` | Result tables (CSV) written by `tools/analyze.py` |
| `report/figures/` | The three figures in the report, drawn by `report/make_report_figures.py` |

## Reproduce the analysis (no API key needed)

Tested with Python 3.14.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python tools/analyze.py
python report/make_report_figures.py
```

`tools/analyze.py` rescores every saved reply with `utils/parse.py` and writes the tables in `report/results/`. Run on
the data in this repository, it reproduces the CSV files here exactly.

## Rerun the API calls

The calls went through the HKU ITS student API gateway, which needs an HKU subscription key. The key is read from the
environment variable `HKU_SUBSCRIPTION_KEY` and is not stored in this repository.

```bash
export HKU_SUBSCRIPTION_KEY=...
python tools/run.py --set main --dry-run
python tools/run.py --set main --run main_rerun --max-calls 300
```

`--dry-run` prints the prompts of the first story and sends nothing. `--run` chooses a new output folder under
`data/raw/`, so the original data are not touched. A run stops at `--max-calls` and resumes where it stopped.

Settings used in every call: one user message, no system prompt, temperature 0, at most 30 output tokens, one reply
per prompt, and a fresh context for every question. Gemini's thinking budget was set to 0. Other settings were the
provider defaults.

| Model | Provider through the gateway | Gateway model ID | Version returned |
| --- | --- | --- | --- |
| GPT-4.1 | Azure OpenAI | `gpt-4.1` | `gpt-4.1-2025-04-14` |
| Gemini 3.5 Flash | Google | `gemini-3.5-flash` | `gemini-3.5-flash` |
| Claude Sonnet 5 | AWS Bedrock | `claude-sonnet-5` | none returned |
| DeepSeek V3.2 | Azure AI Foundry | `DeepSeek-V3.2` | `DeepSeek-V3.2` |

The main run was collected from October 28 to November 4, 2026.

## Data format

Each line of `data/raw/<run>/<model>.jsonl` is one call. The main fields are:

- `trial_id`, `scenario`, `counterbalance` (`a` or `b`, the container order), `condition`, `question`
- `original`, `new`: the two containers of the story; `expected`: the answer if the model tracks access
- `prompt`: the exact text sent; `text`: the raw reply; `answer`: the score (`original`, `new`, `yes`, `no` or
  `invalid`)
- `sent_at` (UTC), `served_model` (the version string the provider returned), `tokens`, `attempts`, `status`, and the
  sampling settings

Condition names: `1_false_belief`, `2_true_belief`, `3_transparent` (Glass), `3c_opaque` (Wood),
`3L_transparent_look` (Glass + look), `3Lc_opaque_look` (Wood + look), `4_message` (Message) and `4c_message_other`
(Message to other). In these names, `c` marks a control and `L` marks a look at the container. Question names:
`belief`, `now`, `start`, `visibility`, and `belief_plain` (the exploratory question without "first").

## AI use

The materials and code were written with Claude (Anthropic), through Claude Code. The report's AI Use Statement
describes how AI was used in each part of the project.
