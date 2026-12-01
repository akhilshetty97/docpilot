# DocPilot

DocPilot reads bank deposit slips. Upload a PDF and it extracts the deposit date, each check's number, amount and date, and the deposit total. It checks that the checks add up to the total and gets a second opinion from another model when they don't. A person approves or corrects every slip before anything counts as final.

It's a learning project for agent patterns: routing between tools, structured output, deterministic checks, a blind second read, and human-in-the-loop review with LangGraph.

![Architecture](docs/architecture.png)

The source for this diagram is [`docs/architecture.excalidraw`](docs/architecture.excalidraw). Open it at [excalidraw.com](https://excalidraw.com) to edit it.

## How a slip moves through the system

1. `POST /upload` stores the PDF at `out/<slip_id>/original.pdf` and inserts a row in `deposit_slips` with status `processing`. The SHA-256 hash of the file is unique, so the same PDF can't be uploaded twice.
2. The LangGraph agent runs with the slip id as its thread id.
3. `inspect_pdf` decides how to read the file. A PDF with a text layer goes to `read_text_layer`, and a scan goes to `read_with_vision`.
4. `validate_llm_output` adds up the checks and compares the sum with the printed total.
5. If the numbers don't match, `reread_with_second_model` reads the PDF again with a different model. That model never sees the first read, the total or the size of the gap.
6. `save_draft` stores everything the reviewer needs in `deposit_slips.agent_output` and sets the status to `needs_review`.
7. `human_review` pauses the graph with `interrupt()`. The state is saved in Postgres, so the run can wait for days and survive restarts.
8. The reviewer resumes the run with a decision: approve the agent's values, or edit them.
9. `apply_review` writes the final values, one row per check in `deposit_slip_checks`, and one row per changed field in `deposit_slip_edits`, then sets the status to `approved`.

## The graph

GitHub renders this diagram from the code (`agent.get_graph().draw_mermaid()`), so it stays accurate when nodes change. Dashed arrows are conditional edges.

```mermaid
graph TD;
	__start__([start]):::first
	inspect_pdf(inspect_pdf)
	read_text_layer(read_text_layer)
	read_with_vision(read_with_vision)
	validate_llm_output(validate_llm_output)
	reread_with_second_model(reread_with_second_model)
	save_draft(save_draft)
	human_review(human_review)
	apply_review(apply_review)
	__end__([end]):::last
	__start__ --> inspect_pdf;
	inspect_pdf -.-> read_text_layer;
	inspect_pdf -.-> read_with_vision;
	read_text_layer --> validate_llm_output;
	read_with_vision --> validate_llm_output;
	validate_llm_output -.-> reread_with_second_model;
	validate_llm_output -.-> save_draft;
	reread_with_second_model --> save_draft;
	save_draft --> human_review;
	human_review --> apply_review;
	apply_review --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```

| Node | What it does | Model |
|---|---|---|
| `inspect_pdf` | Looks at each page with PyMuPDF. A page with an image and fewer than 20 characters of text needs vision. | none |
| `read_text_layer` | Extracts the embedded text and has a model turn it into a `DepositSlip` | gpt-4o-mini |
| `read_with_vision` | Sends the whole PDF in one call, so a front and back are read together | Gemini 3.5 Flash Lite |
| `validate_llm_output` | Plain Python. Errors: no checks, or the sum doesn't match the total. Warnings: check numbers shorter than 3 characters. | none |
| `reread_with_second_model` | Blind second read of the PDF, stored separately as `second_read` | gpt-6-luna |
| `save_draft` | Builds the review package and sets status `needs_review` | none |
| `human_review` | Pauses for a person and validates their decision | none |
| `apply_review` | Writes the approved data in one transaction | none |

## Orchestration

The workflow is a LangGraph `StateGraph` built in `src/agent.py`. Each node is a plain function that reads `DepositSlipState` and returns the fields it changes. Two routers in `src/utils/edges.py` hold the branching rules: `route_by_pdf_type` picks the reader and `route_after_validation` picks between a re-read and the draft.

Persistence comes from `langgraph-checkpoint-postgres`, which stores the state after every step in the same Postgres database as the app. Every run uses `thread_id = slip_id`, so a paused run is always found from the slip id alone. `build_graph(checkpointer=...)` compiles the graph with or without that saver. `langgraph.json` points at the version without it, because `langgraph dev` and Studio bring their own persistence.

The checkpointer can only rebuild classes it has been told about. `CHECKPOINT_SERDE` in `src/db/checkpointer.py` lists `DepositSlip`, `DepositSlipCheck` and `ReviewDecision`. Add any new Pydantic type you put in the state to that list.

## The harness around the models

The models only read. Code decides what happens next, and a person decides what is final.

- Prompts live in `src/utils/prompts.py`. They tell the model to copy values exactly as written, never calculate or correct anything, and leave a field empty when the slip doesn't show it. Slip content is wrapped in tags and treated as data.
- Every read uses structured output (`with_structured_output(DepositSlip)`). The Pydantic schema in `src/utils/objects.py` rejects negative amounts, more than two decimal places and malformed dates before anything reaches the state. Money is `Decimal`, never `float`.
- Validation is deterministic code. The checks either add up to the total or they don't.
- The second read is blind. Showing the model the first answer or the gap would push it toward a number that balances instead of the number on the slip. `compare_reads` in `src/services/review.py` lines the two reads up by check number, and every disagreement goes to the reviewer with both values.
- Nothing is final until a person approves it. The edit log records the agent's value, the reviewer's value and whether the field had been flagged. Over time that log shows whether the flags catch the errors that matter.

## Tools

There are no LLM tool calls yet. The model never chooses an action. Routing is done by code, and the PDF work is ordinary functions in `src/services/pdf.py` built on PyMuPDF:

- `page_needs_vision` decides whether a page is a scan
- `extract_pdf_text` returns the text layer, with layout kept (`sort=True`) so each table row stays on one line
- `pdf_to_base64` prepares the file for multimodal models

`src/services/extraction.py` wraps the two kinds of model call, `read_text_with_model` and `read_pdf_with_model`. Both take the model as an argument, which is how the recovery node reuses the same code with a different provider. `src/utils/tools.py` is empty and reserved for real LLM tools.

## Human review

`human_review` calls `interrupt(review_package)`. The package holds the first read, the second read if there is one, the disagreements between them, and the validation errors and warnings.

Resume with one of these:

```json
{"action": "approve", "reviewer": "akhil"}
```

```json
{
  "action": "edit",
  "reviewer": "akhil",
  "note": "Check 409 is 875.25",
  "deposit_slip": {
    "deposit_date": "2026-11-29",
    "deposit_total": "8714.50",
    "deposit_slip_checks": [
      {"check_number": "409", "check_amount": "875.25", "check_date": "2026-11-26"}
    ]
  }
}
```

Approve keeps the agent's values. Edit must include the full corrected slip. A decision that fails validation doesn't fail the run: the node pauses again and adds a `review_error` to the package. This matters because a resume value that crashes the node stays attached to the checkpoint and is replayed on every later resume.

On resume, LangGraph runs `human_review` again from the top. That is why the database writes live in `save_draft` and `apply_review`, not in `human_review`. Both write functions are idempotent. `apply_review` sends at most five statements however many checks there are: one update, two deletes, and one multi-row insert each for checks and edits (skipped when there are no edits).

## Data model

| Table | Contents |
|---|---|
| `deposit_slips` | One row per upload: file path and hash, status, `agent_output` (the review package as JSONB), and the approved date and total |
| `deposit_slip_checks` | Approved check rows, written by `apply_review` |
| `deposit_slip_edits` | One row per field the reviewer changed, with `was_flagged` |
| `checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations` | LangGraph's saved graph state. Alembic ignores these tables (see `include_object` in `migrations/env.py`). |

Status moves `processing` → `needs_review` → `approved`. The model also defines `rejected` and `failed`, but nothing sets them yet.

## Running it locally

You need [uv](https://docs.astral.sh/uv/) and Docker.

```bash
uv sync
docker compose up -d                  # Postgres 17 on localhost:5433
```

Create `.env` in the project root:

```bash
DATABASE_URL=postgresql+psycopg://docpilot:docpilot@localhost:5433/docpilot
OPENAI_API_KEY=...
GOOGLE_API_KEY=...
# optional, for traces
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=...
LANGSMITH_PROJECT=docpilot
```

Port 5433 is used because a local Homebrew Postgres often already holds 5432.

Create the tables:

```bash
uv run alembic upgrade head            # app tables
uv run python -m src.db.checkpointer   # LangGraph checkpoint tables
```

Start the API and upload a slip:

```bash
uv run uvicorn src.main:app --reload
curl -F "file=@path/to/slip.pdf" localhost:8000/upload
```

The upload endpoint does not start the agent yet. Run it for an uploaded slip with:

```bash
uv run python -m scripts.run_slip <slip_id>
```

The script stops at the review pause and prints the review package. To approve or edit, open the same run in LangGraph Studio and paste a decision into the resume box, or call `graph.invoke(Command(resume=decision), thread_config(slip_id))` from Python.

To use Studio:

```bash
uv run langgraph dev
```

The graph is registered as `reserach_agent` in `langgraph.json`. Studio keeps its threads in its own local storage, separate from the Postgres checkpointer.

### Changing the schema

Edit `src/db/models.py`, then:

```bash
uv run alembic revision --autogenerate -m "describe the change"
uv run alembic upgrade head
```

Read the generated file before applying it. Autogenerate treats a renamed column as a drop plus an add, which loses data. Use `op.alter_column(..., new_column_name=...)` for renames.

## Project layout

```
src/
  main.py                  FastAPI app
  agent.py                 build_graph(): nodes and edges
  controllers/
    upload_controller.py   POST /upload
  db/
    database.py            SQLAlchemy engine, session, get_db
    models.py              deposit_slips, deposit_slip_checks, deposit_slip_edits
    checkpointer.py        Postgres checkpointer, thread_config, allowed state types
  services/
    pdf.py                 PyMuPDF helpers
    extraction.py          model calls that return a DepositSlip
    review.py              compare_reads, build_review_package
    slips.py               status updates and the review write
  utils/
    nodes.py               graph nodes
    edges.py               routers
    states.py              DepositSlipState
    objects.py             Pydantic schemas: DepositSlip, DepositSlipCheck, ReviewDecision
    prompts.py             system and user prompts
    models.py              chat model setup
scripts/
  run_slip.py              run the graph for one slip with the Postgres checkpointer
migrations/                Alembic
docs/                      architecture diagram
```

## Not done yet

- The upload doesn't trigger the agent, and there is no review endpoint. Review happens through Studio or Python.
- There is no reject action, and a run that crashes leaves the slip at `processing`.
- `DepositSlip` has no cash field. A slip with cash fails validation, because the checks alone won't reach the total, and goes through the re-read for that reason.
- `account_last4` is in the database but never extracted.
- The re-read runs once. There is no third read to settle a row the two reads disagree on.
- Progress streaming to a UI.
- An eval set of synthetic slips with labels, to measure field accuracy and how often the flags catch real errors.
