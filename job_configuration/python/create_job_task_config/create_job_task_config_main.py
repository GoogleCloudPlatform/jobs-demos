import os
import sys

from create_job_task_config import create_job_task_config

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
    job_id = "example-task-config-job"

service_account_email = os.environ.get("SERVICE_ACCOUNT_EMAIL") or (
    sys.argv[4] if len(sys.argv) > 4 else None
)
if not service_account_email:
    service_account_email = (
        f"example-runner@{project_id}.iam.gserviceaccount.com"
    )

if __name__ == "__main__":
    create_job_task_config(
        project_id, location_id, job_id, service_account_email
    )
