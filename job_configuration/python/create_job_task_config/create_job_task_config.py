# [START cloudrun_v2_jobs_create_job_task_config]
import sys

from google.api_core import exceptions
from google.cloud import run_v2


def create_job_task_config(
    project_id: str,
    location_id: str,
    job_id: str,
    service_account_email: str,
) -> None:
    """Creates a Cloud Run job with task configuration and a custom service account.

    Configures task count, parallelism, retry count, task timeout, and a
    dedicated user-managed service account on the job execution template.

    Args:
        project_id: Google Cloud project identifier (for example, 'example-project-id').
        location_id: Cloud regional location identifier (for example, 'us-central1').
        job_id: Identifier for the new Cloud Run job (for example, 'example-job-id').
        service_account_email: Email address of the user-managed service account
            attached to each task (for example,
            'example-runner@example-project-id.iam.gserviceaccount.com').
    """
    client = run_v2.JobsClient()
    parent = f"projects/{project_id}/locations/{location_id}"

    container = run_v2.Container(
        image="us-docker.pkg.dev/cloudrun/container/job:latest",
    )
    # Assign a dedicated least-privilege service account and retry/timeout bounds.
    task_template = run_v2.TaskTemplate(
        containers=[container],
        max_retries=3,
        timeout="600s",
        service_account=service_account_email,
    )
    execution_template = run_v2.ExecutionTemplate(
        task_count=2,
        parallelism=2,
        template=task_template,
    )
    job = run_v2.Job(template=execution_template)
    request = run_v2.CreateJobRequest(
        parent=parent,
        job=job,
        job_id=job_id,
    )

    try:
        operation = client.create_job(request=request)
        print(f"Creating job '{job_id}' (operation: {operation.operation.name})...")
        response = operation.result()
    except exceptions.AlreadyExists as err:
        print(
            f"error: job '{job_id}' already exists in location '{location_id}' "
            f"for project '{project_id}': {err.message}",
            file=sys.stderr,
        )
    except exceptions.GoogleAPICallError as err:
        print(
            f"error: failed to create job '{job_id}' in location '{location_id}' "
            f"for project '{project_id}': {err.message}",
            file=sys.stderr,
        )
    else:
        print(f"Resource ID: {response.name}")
        print(f"Creation Date: {response.create_time.isoformat()}")
        print(f"Max Retries: {response.template.template.max_retries}")
        print(f"Parallelism: {response.template.parallelism}")
        print(f"Task Count: {response.template.task_count}")
        print(f"Timeout: {response.template.template.timeout.seconds}s")
# [END cloudrun_v2_jobs_create_job_task_config]
