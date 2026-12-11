import os
import sys

from run_job_overrides import run_job_overrides

project_id = os.environ.get("GOOGLE_CLOUD_PROJECT") or (
    sys.argv[1] if len(sys.argv) > 1 else None
)
if not project_id:
    project_id = "example-project-id"

location_id = os.environ.get("LOCATION_ID") or (
    sys.argv[2] if len(sys.argv) > 2 else None
)
if not location_id:
    location_id = "us-central1"

job_id = os.environ.get("JOB_ID") or (
    sys.argv[3] if len(sys.argv) > 3 else None
)
if not job_id:
    job_id = "example-job-id"

if __name__ == "__main__":
    run_job_overrides(project_id, location_id, job_id)
