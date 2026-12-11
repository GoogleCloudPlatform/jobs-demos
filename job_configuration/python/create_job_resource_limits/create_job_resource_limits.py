# [START cloudrun_v2_jobs_create_job_resource_limits]
import sys

from google.api_core import exceptions
from google.cloud import run_v2


def create_job_resource_limits(
    project_id: str,
    location_id: str,
    job_id: str,
) -> None:
    """Creates a Cloud Run job with explicit CPU and memory resource limits.

    Configures container resource limits on the task template so each job
    execution runs with predictable compute capacity.

    Args:
        project_id: Google Cloud project identifier (for example, 'example-project-id').
        location_id: Cloud regional location identifier (for example, 'us-central1').
        job_id: Identifier for the new Cloud Run job (for example, 'example-job-id').
    """
    client = run_v2.JobsClient()
    parent = f"projects/{project_id}/locations/{location_id}"

    # GPU workloads can also set "nvidia.com/gpu": "1" alongside node_selector.
    resources = run_v2.ResourceRequirements(
        limits={"cpu": "2", "memory": "1Gi"},
    )
    container = run_v2.Container(
        image="us-docker.pkg.dev/cloudrun/container/job:latest",
        resources=resources,
    )
    task_template = run_v2.TaskTemplate(containers=[container])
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
        containers = response.template.template.containers
        limits = containers[0].resources.limits if containers else {}
        print(f"Resource ID: {response.name}")
        print(f"Creation Date: {response.create_time.isoformat()}")
        print(f"Cpu Limit: {limits.get('cpu', '')}")
        print(f"Memory Limit: {limits.get('memory', '')}")
# [END cloudrun_v2_jobs_create_job_resource_limits]
