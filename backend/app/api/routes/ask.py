from fastapi import APIRouter, Depends

from backend.app.api.dependencies import get_orchestrator
from backend.app.orchestration.pipeline import Orchestrator
from backend.app.schemas.contracts import AskRequest, AskResponse


router = APIRouter(prefix="/v1", tags=["chat"])


@router.post("/ask", response_model=AskResponse)
def ask(
    request: AskRequest,
    orchestrator: Orchestrator = Depends(get_orchestrator),
) -> AskResponse:
    return orchestrator.run(request)
