"""Enqueue and inspect background report jobs (SPEC §7.2)."""

from datetime import date

from rq.exceptions import NoSuchJobError
from rq.job import Job

from app.core.config import settings
from app.core.errors import NotFoundError
from app.core.redis import get_reports_queue, get_sync_redis

_WORKER_FUNC = "app.workers.reports.generate_purchase_report"


def enqueue_report(date_from: date, date_to: date) -> Job:
    queue = get_reports_queue()
    return queue.enqueue(
        _WORKER_FUNC,
        date_from.isoformat(),
        date_to.isoformat(),
        job_timeout=180,
        result_ttl=settings.report_result_ttl,
    )


def _fetch(job_id: str) -> Job:
    try:
        return Job.fetch(job_id, connection=get_sync_redis())
    except NoSuchJobError as exc:
        raise NotFoundError(f"Report job {job_id} not found") from exc


def get_status(job_id: str) -> str:
    return _fetch(job_id).get_status()


def get_result_csv(job_id: str) -> str:
    """Return the CSV once the job has finished, else raise NotFound (still running)."""
    job = _fetch(job_id)
    if job.get_status() != "finished" or job.result is None:
        raise NotFoundError(f"Report {job_id} is not ready (status: {job.get_status()})")
    return job.result
