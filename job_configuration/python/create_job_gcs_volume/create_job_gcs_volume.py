# [START cloudrun_v2_jobs_create_job_gcs_volume]
import sys

from google.api_core import exceptions
from google.cloud import run_v2


def create_job_gcs_volume(
    project_id: str,
    location_id: str,
    job_id: str,
    bucket_name: str,
    service_account_email: str,
) -> None:
    """Creates a Cloud Run job that mounts a Cloud Storage bucket as a volume.

    Configures a Cloud Storage volume backed by the specified bucket, mounts it
    into the container filesystem, and attaches a user-managed service account
    to the task template.

    Args:
        project_id: Google Cloud project identifier (for example, 'example-project-id').
        location_id: Cloud regional location identifier (for example, 'us-central1').
        job_id: Identifier for the new Cloud Run job (for example, 'example-job-id').
        bucket_name: Cloud Storage bucket name to mount (for example,
            'example-bucket').
        service_account_email: Email address of the user-managed service account
            with access to the bucket (for example,
            'example-runner@example-project-id.iam.gserviceaccount.com').
    """
    client = run_v2.JobsClient()
    parent = f"projects/{project_id}/locations/{location_id}"

    # Mount the Cloud Storage bucket via Cloud Storage FUSE at /mnt/gcs.
    volume = run_v2.Volume(
        name="gcs-vol",
        gcs=run_v2.GCSVolumeSource(
            bucket=bucket_name,
            read_only=False,
        ),
    )
    volume_mount = run_v2.VolumeMount(
        name="gcs-vol",
        mount_path="/mnt/gcs",
    )
    container = run_v2.Container(
        image="us-docker.pkg.dev/cloudrun/container/job:latest",
        volume_mounts=[volume_mount],
    )
    task_template = run_v2.TaskTemplate(
        containers=[container],
        volumes=[volume],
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
        volumes = response.template.template.volumes
        volume_name = volumes[0].name if volumes else ""
        containers = response.template.template.containers
        mount_path = (
            containers[0].volume_mounts[0].mount_path
            if containers and containers[0].volume_mounts
            else ""
        )
        print(f"Resource ID: {response.name}")
        print(f"Creation Date: {response.create_time.isoformat()}")
        print(f"Mount Path: {mount_path}")
        print(f"Volume Name: {volume_name}")
# [END cloudrun_v2_jobs_create_job_gcs_volume]
