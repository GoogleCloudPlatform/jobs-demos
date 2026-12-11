# [START cloudrun_v2_jobs_run_job_overrides]
import sys

from google.api_core import exceptions
from google.cloud import run_v2


def run_job_overrides(
    project_id: str,
    location_id: str,
    job_id: str,
) -> None:
    """Executes an existing Cloud Run job with per-execution overrides.

    Overrides the task count, container arguments, and container environment
    variables for a single execution without modifying the saved job definition.

    Args:
        project_id: Google Cloud project identifier (for example, 'example-project-id').
        location_id: Cloud regional location identifier (for example, 'us-central1').
        job_id: Identifier of the existing Cloud Run job (for example, 'example-job-id').
    """
    client = run_v2.JobsClient()
    name = f"projects/{project_id}/locations/{location_id}/jobs/{job_id}"

    # Per-execution overrides apply only to this run and leave the job template unchanged.
    env_override = run_v2.EnvVar(
        name="EXAMPLE_ENV",
        value="example-override-value",
    )
    container_override = run_v2.RunJobRequest.Overrides.ContainerOverride(
        args=["--example-flag=true"],
        env=[env_override],
    )
    overrides = run_v2.RunJobRequest.Overrides(
        task_count=2,
        container_overrides=[container_override],
    )
    request = run_v2.RunJobRequest(
        name=name,
        overrides=overrides,
    )

    try:
        operation = client.run_job(request=request)
        print(f"Running job '{job_id}' (operation: {operation.operation.name})...")
        response = operation.result()
    except exceptions.NotFound as err:
        print(
            f"error: job '{job_id}' not found in location '{location_id}' "
            f"for project '{project_id}': {err.message}",
            file=sys.stderr,
        )
    except exceptions.GoogleAPICallError as err:
        print(
            f"error: failed to run job '{job_id}' in location '{location_id}' "
            f"for project '{project_id}': {err.message}",
            file=sys.stderr,
        )
    else:
        print(f"Resource ID: {response.name}")
        print(f"Creation Date: {response.create_time.isoformat()}")
        print(f"Succeeded Count: {response.succeeded_count}")
        print(f"Task Count: {response.task_count}")
        print(f"Uid: {response.uid}")
# [END cloudrun_v2_jobs_run_job_overrides]
