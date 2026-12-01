"""Run the graph for one uploaded slip with the Postgres checkpointer.

Usage: uv run python -m scripts.run_slip <deposit_slip_id>
"""
import sys
from pprint import pprint

from src.agent import build_graph
from src.db.checkpointer import open_checkpointer, thread_config
from src.db.database import SessionLocal
from src.db.models import DepositSlip

slip_id = sys.argv[1]

# The slip id is the only input; the file path comes from the database.
with SessionLocal() as db:
    slip = db.get(DepositSlip, slip_id)
    if slip is None:
        sys.exit(f"No deposit slip with id {slip_id}")
    file_path = slip.file_path

with open_checkpointer() as saver:
    graph = build_graph(checkpointer=saver)
    config = thread_config(slip_id)

    try:
        graph.invoke({"deposit_slip_id": slip_id, "file_path": file_path}, config)
    except Exception as error:
        print(f"Run failed: {type(error).__name__}: {error}")

    # Whatever happened, the checkpointer saved the state up to the last finished node.
    snapshot = graph.get_state(config)
    print("Next node(s):", snapshot.next)
    pprint({key: value for key, value in snapshot.values.items() if key != "messages"})

    for pending in snapshot.interrupts:
        print("\nWaiting for review. Package sent to the reviewer:")
        pprint(pending.value)
