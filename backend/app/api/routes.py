import uuid
from typing import List
from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile, status

from app.database.db import (
    create_investigation,
    get_investigation,
    list_investigations,
)
from app.schemas.investigation import (
    InvestigationCreateResponse,
    InvestigationListItem,
    InvestigationReport,
    Language,
    TextInvestigateRequest,
    UrlInvestigateRequest,
)
from app.services.image_reader import (
    MAX_IMAGE_BYTES,
    ImageReadError,
    ImageValidationError,
    extract_text_from_image,
)
from app.services.pipeline import run_investigation
from app.services.safe_fetch import UnsafeURLError, validate_safe_url

router = APIRouter()


@router.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok"}


@router.post(
    "/investigate/text",
    response_model=InvestigationCreateResponse,
    status_code=status.HTTP_200_OK,
    tags=["Investigation"],
)
def investigate_text(
    payload: TextInvestigateRequest,
    background_tasks: BackgroundTasks,
):
    text_content = payload.text.strip()
    if not text_content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Text cannot be empty or only whitespace.",
        )

    # Generate a unique investigation ID
    investigation_id = f"inv_{uuid.uuid4().hex[:12]}"

    create_investigation(
        investigation_id=investigation_id,
        original_input=text_content,
        language=payload.language.value,
        input_type="text",
    )

    # Queue the background task
    background_tasks.add_task(run_investigation, investigation_id)

    return InvestigationCreateResponse(investigation_id=investigation_id)


@router.post(
    "/investigate/image",
    response_model=InvestigationCreateResponse,
    status_code=status.HTTP_200_OK,
    tags=["Investigation"],
)
async def investigate_image(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    language: Language = Form(Language.EN),
):
    # Read at most MAX_IMAGE_BYTES + 1 so oversized uploads are rejected without buffering gigabytes
    raw_bytes = await file.read(MAX_IMAGE_BYTES + 1)
    await file.close()

    try:
        extracted_text = extract_text_from_image(raw_bytes)
    except ImageValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except ImageReadError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    investigation_id = f"inv_{uuid.uuid4().hex[:12]}"

    # Never store the raw image file beyond the request
    create_investigation(
        investigation_id=investigation_id,
        original_input="[Image upload]",
        language=language.value,
        input_type="image",
    )

    background_tasks.add_task(run_investigation, investigation_id, extracted_text=extracted_text)

    return InvestigationCreateResponse(investigation_id=investigation_id)


@router.post(
    "/investigate/url",
    response_model=InvestigationCreateResponse,
    status_code=status.HTTP_200_OK,
    tags=["Investigation"],
)
def investigate_url(
    payload: UrlInvestigateRequest,
    background_tasks: BackgroundTasks,
):
    url_content = payload.url.strip()
    if not url_content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="URL cannot be empty.",
        )

    try:
        validated_url, _ = validate_safe_url(url_content)
    except UnsafeURLError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    investigation_id = f"inv_{uuid.uuid4().hex[:12]}"

    create_investigation(
        investigation_id=investigation_id,
        original_input=validated_url,
        language=payload.language.value,
        input_type="url",
    )

    background_tasks.add_task(run_investigation, investigation_id)

    return InvestigationCreateResponse(investigation_id=investigation_id)


@router.post(
    "/investigate/image",
    response_model=InvestigationCreateResponse,
    status_code=status.HTTP_200_OK,
    tags=["Investigation"],
)
async def investigate_image(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    language: Language = Form(Language.EN),
):
    # Read at most MAX_IMAGE_BYTES + 1 so oversized uploads are rejected without buffering gigabytes
    raw_bytes = await file.read(MAX_IMAGE_BYTES + 1)
    await file.close()

    try:
        extracted_text = extract_text_from_image(raw_bytes)
    except ImageValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except ImageReadError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    investigation_id = f"inv_{uuid.uuid4().hex[:12]}"

    # Never store the raw image file beyond the request
    create_investigation(
        investigation_id=investigation_id,
        original_input="[Image upload]",
        language=language.value,
        input_type="image",
    )

    background_tasks.add_task(run_investigation, investigation_id, extracted_text=extracted_text)

    return InvestigationCreateResponse(investigation_id=investigation_id)


@router.get(
    "/investigations/{investigation_id}",
    response_model=InvestigationReport,
    tags=["Investigation"],
)
def get_investigation_by_id(investigation_id: str):
    investigation = get_investigation(investigation_id)
    if not investigation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Investigation '{investigation_id}' not found.",
        )
    return investigation


@router.get(
    "/investigations",
    response_model=List[InvestigationListItem],
    tags=["Investigation"],
)
def get_investigations_list():
    return list_investigations()
