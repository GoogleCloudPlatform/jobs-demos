# [START cloudrun_v2_jobs_create_job_env_and_labels]
import sys

from google.api_core import exceptions
from google.cloud import run_v2


def create_job_env_and_labels(
    project_id: str,
    location_id: str,
    job_id: str,
) -> None:
    """Creates a Cloud Run job with container environment variables and job labels.

    Sets static runtime configuration on the job container and attaches
    resource labels for filtering and cost attribution.

    Args:
        project_id: Google Cloud project identifier (for example, 'example-project-id').
        location_id: Cloud regional location identifier (for example, 'us-central1').
        job_id: Identifier for the new Cloud Run job (for example, 'example-job-id').
    """
    client = run_v2.JobsClient()
    parent = f"projects/{project_id}/locations/{location_id}"

    # Pass non-sensitive runtime settings via environment variables and organize jobs with labels.
    env_vars = [
        run_v2.EnvVar(name="EXAMPLE_MODE", value="batch"),
        run_v2.EnvVar(name="BATCH_SIZE", value="100"),
    ]
    container = run_v2.Container(
        image="us-docker.pkg.dev/cloudrun/container/job:latest",
        env=env_vars,
    )
    task_template = run_v2.TaskTemplate(containers=[container])
    execution_template = run_v2.ExecutionTemplate(template=task_template)
    job = run_v2.Job(
        labels={"environment": "example", "team": "batch"},
        template=execution_template,
    )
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
        containers = response.template.template.containers
        env_count = len(containers[0].env) if containers else 0
        print(f"Resource ID: {response.name}")
        print(f"Creation Date: {response.create_time.isoformat()}")
        print(f"Env Var Count: {env_count}")
        print(f"Label Count: {len(response.labels)}")
# [END cloudrun_v2_jobs_create_job_env_and_labels]
