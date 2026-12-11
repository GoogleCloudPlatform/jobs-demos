# [START cloudrun_v2_jobs_create_job_secrets]
import sys

from google.api_core import exceptions
from google.cloud import run_v2


def create_job_secrets(
    project_id: str,
    location_id: str,
    job_id: str,
    secret_id: str,
    service_account_email: str,
) -> None:
    """Creates a Cloud Run job that mounts a Secret Manager secret as an env var.

    Configures an environment variable backed by a Secret Manager secret version
    and attaches a dedicated user-managed service account to the task template.

    Args:
        project_id: Google Cloud project identifier (for example, 'example-project-id').
        location_id: Cloud regional location identifier (for example, 'us-central1').
        job_id: Identifier for the new Cloud Run job (for example, 'example-job-id').
        secret_id: Secret Manager secret name or resource path (for example,
            'example-secret').
        service_account_email: Email address of the user-managed service account
            with access to the secret (for example,
            'example-runner@example-project-id.iam.gserviceaccount.com').
    """
    client = run_v2.JobsClient()
    parent = f"projects/{project_id}/locations/{location_id}"

    # Reference the secret by ID rather than embedding secret values in config.
    secret_env = run_v2.EnvVar(
        name="EXAMPLE_SECRET",
        value_source=run_v2.EnvVarSource(
            secret_key_ref=run_v2.SecretKeySelector(
                secret=secret_id,
                version="latest",
            ),
        ),
    )
    container = run_v2.Container(
        image="us-docker.pkg.dev/cloudrun/container/job:latest",
        env=[secret_env],
    )
    task_template = run_v2.TaskTemplate(
        containers=[container],
        service_account=service_account_email,
    )
    execution_template = run_v2.ExecutionTemplate(template=task_template)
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
        # Log only the secret resource identifier, never the secret payload.
        containers = response.template.template.containers
        secret_name = (
            containers[0].env[0].value_source.secret_key_ref.secret
            if containers and containers[0].env
            else ""
        )
        print(f"Resource ID: {response.name}")
        print(f"Creation Date: {response.create_time.isoformat()}")
        print(f"Secret Name: {secret_name}")
        print(f"Task Count: {response.template.task_count}")
# [END cloudrun_v2_jobs_create_job_secrets]
