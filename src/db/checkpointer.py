from collections.abc import Iterator
from contextlib import contextmanager

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from psycopg import Connection
from psycopg.rows import dict_row

from src.db.database import DATABASE_URL

# The checkpointer talks to psycopg directly, which wants a plain postgresql:// URL.
CHECKPOINT_DB_URL = DATABASE_URL.replace("postgresql+psycopg://", "postgresql://", 1)

# Classes the checkpointer may rebuild when loading saved state. Add new state types here.
CHECKPOINT_SERDE = JsonPlusSerializer(
    allowed_msgpack_modules=[
        ("src.utils.objects", "DepositSlip"),
        ("src.utils.objects", "DepositSlipCheck"),
        ("src.utils.objects", "ReviewDecision"),
    ]
)

def thread_config(deposit_slip_id: str) -> dict:
    """LangGraph run config: one thread per slip, so a paused run is found by its slip id."""
    return {"configurable": {"thread_id": str(deposit_slip_id)}}


@contextmanager
def open_checkpointer() -> Iterator[PostgresSaver]:
    """A Postgres checkpointer that knows our state types. Use it in a `with` block."""
    with Connection.connect(
        CHECKPOINT_DB_URL, autocommit=True, prepare_threshold=0, row_factory=dict_row
    ) as conn:
        yield PostgresSaver(conn, serde=CHECKPOINT_SERDE)


def setup_checkpointer() -> None:
    """Create the checkpointer's tables. Run once, and again after upgrading the package."""
    with open_checkpointer() as saver:
        saver.setup()


if __name__ == "__main__":
    setup_checkpointer()
    print("checkpoint tables ready")