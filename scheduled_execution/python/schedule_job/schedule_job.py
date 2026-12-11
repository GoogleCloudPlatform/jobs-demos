# [START cloudrun_v2_jobs_schedule_job]
import sys

from google.api_core import exceptions
from google.cloud import scheduler_v1


def schedule_job(
    project_id: str,
    scheduler_location: str,
    scheduler_job_id: str,
    cloud_run_location: str,
    run_job_id: str,
    service_account_email: str,
    schedule: str = "0 9 * * *",
    time_zone: str = "UTC",
) -> None:
    """Creates a Cloud Scheduler job that triggers a Cloud Run job on a schedule.

    Configures an HTTP POST target against the Cloud Run v2 Jobs `:run`
    endpoint using OAuth token authentication with a dedicated least-privilege
    invoker service account.

    Args:
        project_id: Google Cloud project identifier (for example, 'example-project-id').
        scheduler_location: Cloud Scheduler regional location (for example, 'us-central1').
        scheduler_job_id: Identifier for the new Cloud Scheduler job (for example,
            'example-scheduler-job').
        cloud_run_location: Cloud Run regional location (for example, 'us-central1').
        run_job_id: Identifier of the target Cloud Run job (for example, 'example-run-job').
        service_account_email: Email address of the invoker service account with
            `roles/run.invoker` on the target Cloud Run job (for example,
            'example-invoker@example-project-id.iam.gserviceaccount.com').
        schedule: Cron schedule expression (defaults to '0 9 * * *').
        time_zone: Time zone name from the tz database (defaults to 'UTC').
    """
    client = scheduler_v1.CloudSchedulerClient()
    parent = f"projects/{project_id}/locations/{scheduler_location}"
    job_name = f"{parent}/jobs/{scheduler_job_id}"
    run_uri = (
        f"https://run.googleapis.com/v2/projects/{project_id}"
        f"/locations/{cloud_run_location}/jobs/{run_job_id}:run"
    )

    # Use OAuth token authentication because the target is a Google API (*.googleapis.com).
    oauth_token = scheduler_v1.OAuthToken(
        service_account_email=service_account_email,
        scope="https://www.googleapis.com/auth/cloud-platform",
    )
    http_target = scheduler_v1.HttpTarget(
        uri=run_uri,
        http_method=scheduler_v1.HttpMethod.POST,
        oauth_token=oauth_token,
    )
    job = scheduler_v1.Job(
        name=job_name,
        http_target=http_target,
        schedule=schedule,
        time_zone=time_zone,
    )
    request = scheduler_v1.CreateJobRequest(
        parent=parent,
        job=job,
    )

    try:
        response = client.create_job(request=request)
    except exceptions.AlreadyExists as err:
        print(
            f"error: scheduler job '{scheduler_job_id}' already exists in "
            f"location '{scheduler_location}' for project '{project_id}': {err.message}",
            file=sys.stderr,
        )
    else:
        print(f"Resource ID: {response.name}")
        print(f"Schedule: {response.schedule}")
        print(f"State: {response.state.name}")
        print(f"Time Zone: {response.time_zone}")
# [END cloudrun_v2_jobs_schedule_job]
