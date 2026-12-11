# [START cloudrun_v2_jobs_create_job_delayed]
import sys

from google.api import launch_stage_pb2
from google.api_core import exceptions
from google.cloud import run_v2


def create_job_delayed(
    project_id: str,
    location_id: str,
    job_id: str,
) -> None:
    """Creates a Cloud Run job configured for delayed execution.

    Enables delayed execution on the job execution template so Cloud Run can
    schedule executions within a flexible window based on available capacity.

    Args:
        project_id: Google Cloud project identifier (for example, 'example-project-id').
        location_id: Cloud regional location identifier (for example, 'us-central1').
        job_id: Identifier for the new Cloud Run job (for example, 'example-job-id').
    """
    client = run_v2.JobsClient()
    parent = f"projects/{project_id}/locations/{location_id}"

    container = run_v2.Container(
        image="us-docker.pkg.dev/cloudrun/container/job:latest",
    )
    task_template = run_v2.TaskTemplate(containers=[container])
    # Delayed execution is a preview feature and requires the BETA launch stage.
    execution_template = run_v2.ExecutionTemplate(
        delay_execution=True,
        template=task_template,
    )
    job = run_v2.Job(
        launch_stage=launch_stage_pb2.LaunchStage.BETA,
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
        delay_execution = str(response.template.delay_execution).lower()
        print(f"Resource ID: {response.name}")
        print(f"Creation Date: {response.create_time.isoformat()}")
        print(f"Delay Execution: {delay_execution}")
        print(f"Task Count: {response.template.task_count}")
# [END cloudrun_v2_jobs_create_job_delayed]
