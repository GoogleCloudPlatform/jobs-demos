# [START cloudrun_v2_jobs_create_job_sidecar]
import sys

from google.api_core import exceptions
from google.cloud import run_v2


def create_job_sidecar(
    project_id: str,
    location_id: str,
    job_id: str,
) -> None:
    """Creates a Cloud Run job with a primary container and a sidecar container.

    Configures a multi-container task template where the primary container
    depends on the sidecar container starting first.

    Args:
        project_id: Google Cloud project identifier (for example, 'example-project-id').
        location_id: Cloud regional location identifier (for example, 'us-central1').
        job_id: Identifier for the new Cloud Run job (for example, 'example-job-id').
    """
    client = run_v2.JobsClient()
    parent = f"projects/{project_id}/locations/{location_id}"

    # Start the sidecar container before the primary application container.
    primary_container = run_v2.Container(
        name="app",
        image="us-docker.pkg.dev/cloudrun/container/job:latest",
        depends_on=["sidecar"],
    )
    sidecar_probe = run_v2.Probe(
        tcp_socket=run_v2.TCPSocketAction(port=8080),
    )
    sidecar_container = run_v2.Container(
        name="sidecar",
        image="us-docker.pkg.dev/cloudrun/container/job:latest",
        startup_probe=sidecar_probe,
    )
    task_template = run_v2.TaskTemplate(
        containers=[primary_container, sidecar_container],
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
        containers = response.template.template.containers
        container_names = ", ".join(c.name for c in containers)
        print(f"Resource ID: {response.name}")
        print(f"Creation Date: {response.create_time.isoformat()}")
        print(f"Container Count: {len(containers)}")
        print(f"Containers: {container_names}")
# [END cloudrun_v2_jobs_create_job_sidecar]
