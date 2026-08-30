import os
import shutil
import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import get_current_user, require_admin_or_hr
from app.config import get_settings
from app.database import get_db
from app.models.documents import Document, DocumentVersion
from app.models.enums import DocumentCategory
from app.models.org import User
from app.rag.ingestion import ingest_document_version
from app.schemas.documents import DocumentOut, DocumentDetailOut, DocumentVersionOut
from app.services.audit import log_action

router = APIRouter(prefix="/api/documents", tags=["documents"])
settings = get_settings()


def _document_to_out(doc: Document) -> DocumentOut:
    return DocumentOut(
        id=doc.id,
        title=doc.title,
        category=doc.category.value,
        owner=doc.owner.full_name if doc.owner else None,
        allowed_roles=doc.allowed_roles,
        created_at=doc.created_at,
        current_version=DocumentVersionOut.model_validate(doc.current_version) if doc.current_version else None,
        version_count=len(doc.versions),
    )


@router.get("", response_model=list[DocumentOut])
def list_documents(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    docs = db.scalars(select(Document).order_by(Document.title)).all()
    # Backend-enforced filtering -- never rely on frontend hiding.
    visible = []
    for d in docs:
        allowed = [r.strip() for r in d.allowed_roles.split(",") if r.strip()]
        if not allowed or user.role.value in allowed:
            visible.append(d)
    return [_document_to_out(d) for d in visible]


@router.get("/{document_id}", response_model=DocumentDetailOut)
def get_document(document_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    allowed = [r.strip() for r in doc.allowed_roles.split(",") if r.strip()]
    if allowed and user.role.value not in allowed:
        raise HTTPException(status_code=403, detail="You do not have access to this document")

    base = _document_to_out(doc)
    return DocumentDetailOut(**base.model_dump(), versions=[DocumentVersionOut.model_validate(v) for v in doc.versions])


@router.post("/upload", response_model=DocumentOut)
async def upload_document(
    title: str = Form(...),
    category: str = Form("GENERAL"),
    allowed_roles: str = Form(""),  # e.g. "ADMIN,HR" or "" for everyone
    existing_document_id: str | None = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_admin_or_hr),
):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in settings.ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type '{ext}'. Allowed: {settings.ALLOWED_UPLOAD_EXTENSIONS}")

    contents = await file.read()
    size_mb = len(contents) / (1024 * 1024)
    if size_mb > settings.MAX_UPLOAD_MB:
        raise HTTPException(status_code=400, detail=f"File too large ({size_mb:.1f}MB). Limit is {settings.MAX_UPLOAD_MB}MB.")

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    stored_name = f"{uuid.uuid4()}{ext}"
    stored_path = os.path.join(settings.UPLOAD_DIR, stored_name)
    with open(stored_path, "wb") as f:
        f.write(contents)

    try:
        if existing_document_id:
            document = db.get(Document, existing_document_id)
            if not document:
                raise HTTPException(status_code=404, detail="Document to version not found")
        else:
            try:
                cat_enum = DocumentCategory(category)
            except ValueError:
                cat_enum = DocumentCategory.GENERAL
            document = Document(
                title=title,
                category=cat_enum,
                owner_id=user.employee.id if user.employee else None,
                allowed_roles=allowed_roles,
            )
            db.add(document)
            db.flush()

        ingest_document_version(
            db,
            document=document,
            file_path=stored_path,
            file_type=ext,
            filename=file.filename or stored_name,
            uploaded_by_id=user.id,
        )
        log_action(db, user=user, action="UPLOAD_DOCUMENT", resource=document.title, success=True)
    except Exception as exc:  # noqa: BLE001
        log_action(db, user=user, action="UPLOAD_DOCUMENT", resource=title, success=False, detail=str(exc))
        raise HTTPException(status_code=422, detail=f"Ingestion failed: {exc}") from exc
    finally:
        # Uploaded originals are kept under UPLOAD_DIR for audit purposes;
        # remove this cleanup call if you'd rather delete them post-ingest.
        pass

    db.refresh(document)
    return _document_to_out(document)


@router.post("/{document_id}/reindex", response_model=DocumentOut)
def reindex_document(document_id: str, db: Session = Depends(get_db), user: User = Depends(require_admin_or_hr)):
    """Re-runs ingestion on the current version's stored file (useful if
    the embedding model or chunking config changed)."""
    document = db.get(Document, document_id)
    if not document or not document.current_version:
        raise HTTPException(status_code=404, detail="Document or current version not found")

    version = document.current_version
    stored_path = os.path.join(settings.UPLOAD_DIR, version.filename)
    if not os.path.exists(stored_path):
        # Fall back to re-chunking/embedding the already-extracted text.
        from app.rag.chunking import chunk_text
        from app.rag.embeddings import get_embedding_provider
        from app.models.documents import DocumentChunk

        for c in list(version.chunks):
            db.delete(c)
        db.flush()
        chunks = chunk_text(version.raw_text)
        vectors = get_embedding_provider().embed(chunks)
        for idx, (content, vector) in enumerate(zip(chunks, vectors)):
            db.add(DocumentChunk(version_id=version.id, chunk_index=idx, content=content, embedding=vector))
        version.chunk_count = len(chunks)
        db.commit()
    else:
        ingest_document_version(
            db,
            document=document,
            file_path=stored_path,
            file_type=version.file_type,
            filename=version.filename,
            uploaded_by_id=user.id,
        )

    log_action(db, user=user, action="REINDEX_DOCUMENT", resource=document.title, success=True)
    db.refresh(document)
    return _document_to_out(document)
