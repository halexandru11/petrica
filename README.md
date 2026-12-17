# Petrica

Petrica implements Nala2BPMN's method for turning process descriptions into BPMN 2.0 models. GPT-6 Luna reformulates the description, extracts activities and events, integrates their names into the text, extracts immediate dependencies, and classifies branching relations. Code discovers gateways and builds loops from those relations.

## Generate a model

Install [uv](https://docs.astral.sh/uv/) [Graphviz](https://graphviz.org/download/), and the [Codex CLI](https://developers.openai.com/codex/cli). Make sure `dot` and `codex` are on your path. Run `codex login` and sign in with ChatGPT. Generation uses the local Codex allowance.

```sh
uv run petrica generate description.txt --review --output runs/example
```

With `--review`, the CLI opens the reformulation in `$VISUAL` or `$EDITOR` before generating the BPMN. Save and close the editor to continue. Open `process.bpmn` in a BPMN viewer. Generation errors are recorded in `run.json`. If enough information exists to draw a diagram after a failure, the CLI writes `process.partial.bpmn` and exits with a failure status.

## Open the web interface

The web interface in [frontend](frontend) needs [Node.js](https://nodejs.org/) 26.15 and [pnpm](https://pnpm.io/) 12.29. Start the API and the interface in two terminals:

```sh
uv run petrica serve
cd frontend && pnpm install && pnpm dev
```

Open `http://localhost:5173`. Enter a description, review the reformulation, then preview and download the BPMN. To inspect an evaluation result, open its `.bpmn` file in the page. Opening a file uses no Codex turns. The development server forwards `/reformulate` and `/generate` to the API on `127.0.0.1:8000`, which accepts only requests that come from that address. `pnpm build` builds and typechecks the interface, and `pnpm start` serves the build on `http://localhost:4173` with the same forwarding.

The frontend validates API data with Zod schemas generated from the Pydantic models. After changing a request or response model, run `pnpm api:generate` in `frontend`. `pnpm check` runs formatting, lint, the stale-schema check, tests and the build.

## Evaluate

```sh
uv run petrica evaluate --cases 1.3 5.4 --output runs/pilot
uv run petrica evaluate --output runs/pet
```

The evaluation runs each case twice at medium reasoning effort and feeds the reformulation through without user edits. The input is reconstructed from the pinned PET dataset tokens. Use `--effort high` or `--effort xhigh` with a new output directory to investigate extraction errors. If an evaluation is interrupted, run the same command again. It keeps the recorded runs and generates the missing ones. It refuses to resume when the effort, model, dataset, or prompts differ. Each run saves its description, intermediate outputs, status and usage. `runs.csv` includes all attempts and counts activities, sequence flows, and gateways.

For each case with a successful run, `review.csv` links the source description and the least complex output, using the mean of the five counts as in the paper. Score each diagram against the description from 1 to 5 on understandability, correctness, completeness, relevance, and ease of updating. The paper used twelve BPMN reviewers. This sheet supports the project's own review.

The [paper](https://www.researchgate.net/publication/385975744_A_Decomposed_Hybrid_Approach_to_Business_Process_Modeling_with_LLMs) describes the evaluation and LLM stages. The authors' [technical report](https://github.com/NourEldin-Ali/NaLa2BPMN/blob/d5963d09db4d8ad4833a5c2ffae6dcda7e4b3c9e/Nala2BPMN___technical_report.pdf) gives the gateway and loop algorithms. The prompts in [src/petrica/prompts](src/petrica/prompts) are reconstructed from the published descriptions and follow the paper's template: role, context, task, specific instructions, output format and examples, and input. `context.md` holds the shared role and context. [builder.py](src/petrica/builder.py) names the report's algorithm for each function and marks Petrica's deviations.

```sh
uv run python -m unittest discover -s tests
uv run pyright
```

Pyright checks `src` and `tests` in strict mode. Every function needs parameter and return annotations.
