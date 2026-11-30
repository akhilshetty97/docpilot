import hashlib
import shutil
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.db.database import get_db
from src.db.models import DepositSlip

router = APIRouter(prefix="/upload", tags=["upload"])

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = PROJECT_ROOT / "out"  # out/<slip_id>/original.pdf, crops, review.json

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
PDF_MAGIC = b"%PDF-"


def _duplicate_error(slip_id: uuid.UUID) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={"message": "This file was already uploaded.", "slip_id": str(slip_id)},
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def upload_deposit_slip(
    file: Annotated[UploadFile, File()],
    db: Annotated[Session, Depends(get_db)],
):
    # Read at most MAX_FILE_SIZE + 1 bytes so an oversized upload is caught without loading all of it.
    data = file.file.read(MAX_FILE_SIZE + 1)
    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "File is larger than 10 MB.")
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File is empty.")

    # Check the bytes, not just the client-supplied content type or filename.
    if not data.startswith(PDF_MAGIC):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only PDF files are accepted.")

    file_hash = hashlib.sha256(data).hexdigest()

    existing_id = db.scalar(select(DepositSlip.id).where(DepositSlip.file_hash == file_hash))
    if existing_id is not None:
        raise _duplicate_error(existing_id)

    slip_id = uuid.uuid4()
    slip_dir = OUT_DIR / str(slip_id)
    file_path = slip_dir / "original.pdf"

    slip = DepositSlip(id=slip_id, file_path=str(file_path), file_hash=file_hash)
    db.add(slip)
    try:
        # Flush first: the unique constraint on file_hash catches a duplicate that raced past the check above.
        db.flush()
        slip_dir.mkdir(parents=True, exist_ok=True)
        file_path.write_bytes(data)
        db.commit()
    except IntegrityError:
        db.rollback()
        shutil.rmtree(slip_dir, ignore_errors=True)
        existing_id = db.scalar(select(DepositSlip.id).where(DepositSlip.file_hash == file_hash))
        raise _duplicate_error(existing_id)
    except Exception:
        db.rollback()
        shutil.rmtree(slip_dir, ignore_errors=True)
        raise

    return {
        "slip_id": str(slip.id),
        "status": slip.status,
        "file_hash": file_hash,
        "file_path": str(file_path.relative_to(PROJECT_ROOT)),
    }
