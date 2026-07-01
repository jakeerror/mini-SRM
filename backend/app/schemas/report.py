from datetime import date

from pydantic import BaseModel, model_validator


class ReportRequest(BaseModel):
    date_from: date
    date_to: date

    @model_validator(mode="after")
    def check_range(self) -> "ReportRequest":
        if self.date_from > self.date_to:
            raise ValueError("date_from must not be after date_to")
        return self


class ReportJobResponse(BaseModel):
    job_id: str
    status: str
