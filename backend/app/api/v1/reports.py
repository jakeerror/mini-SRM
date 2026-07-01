from fastapi import APIRouter, Depends, Request, Response, status

from app.core.config import settings
from app.core.deps import require_approver
from app.core.rate_limit import limiter, user_or_ip_key
from app.schemas.report import ReportJobResponse, ReportRequest
from app.services import reports as svc

router = APIRouter(
    prefix="/reports", tags=["reports"], dependencies=[Depends(require_approver)]
)


@router.post(
    "/purchases",
    response_model=ReportJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit(settings.rate_limit_reports, key_func=user_or_ip_key)
async def request_report(request: Request, payload: ReportRequest) -> ReportJobResponse:
    """Enqueue a purchase report; returns a job id to poll. Rate limited per user."""
    job = svc.enqueue_report(payload.date_from, payload.date_to)
    return ReportJobResponse(job_id=job.id, status=job.get_status())


@router.get("/{job_id}", response_model=ReportJobResponse)
async def report_status(job_id: str) -> ReportJobResponse:
    return ReportJobResponse(job_id=job_id, status=svc.get_status(job_id))


@router.get("/{job_id}/download")
async def download_report(job_id: str) -> Response:
    csv_text = svc.get_result_csv(job_id)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="report_{job_id}.csv"'},
    )
