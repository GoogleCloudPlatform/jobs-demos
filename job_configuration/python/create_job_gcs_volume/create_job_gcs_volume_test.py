from unittest import mock

import create_job_gcs_volume
import pytest
from google.api_core import exceptions, operation
from google.cloud import run_v2
from google.longrunning import operations_pb2
from google.protobuf import timestamp_pb2


def test_create_job_gcs_volume_success(
    capsys: pytest.CaptureFixture[str],
) -> None:
    expected_job = run_v2.Job(
        name="projects/example-project/locations/us-central1/jobs/example-job",
        create_time=timestamp_pb2.Timestamp(seconds=1700000000),
        etag="example-etag",
        generation=1,
        template=run_v2.ExecutionTemplate(
            template=run_v2.TaskTemplate(
                containers=[
                    run_v2.Container(
                        image="us-docker.pkg.dev/cloudrun/container/job:latest",
                        volume_mounts=[
                            run_v2.VolumeMount(
                                name="gcs-vol",
                                mount_path="/mnt/gcs",
                            ),
                        ],
                    ),
                ],
                volumes=[
                    run_v2.Volume(
                        name="gcs-vol",
                        gcs=run_v2.GCSVolumeSource(
                            bucket="example-bucket",
                            read_only=False,
                        ),
                    ),
                ],
                service_account="example-runner@example-project.iam.gserviceaccount.com",
            ),
        ),
    )
    mock_op = mock.create_autospec(
        operation.Operation, instance=True, spec_set=True
    )
    mock_op.operation = operations_pb2.Operation(
        name="projects/example-project/locations/us-central1/operations/op-123"
    )
    mock_op.result.return_value = expected_job

    with mock.patch.object(
        create_job_gcs_volume.run_v2,
        "JobsClient",
        autospec=True,
        spec_set=True,
    ) as mock_client_cls:
        mock_client = mock_client_cls.return_value
        mock_client.create_job.return_value = mock_op

        create_job_gcs_volume.create_job_gcs_volume(
            "example-project",
            "us-central1",
            "example-job",
            "example-bucket",
            "example-runner@example-project.iam.gserviceaccount.com",
        )

    mock_client_cls.assert_called_once_with()
    mock_client.create_job.assert_called_once()
    request = mock_client.create_job.call_args.kwargs["request"]
    assert isinstance(request, run_v2.CreateJobRequest)
    assert request.parent == "projects/example-project/locations/us-central1"
    assert request.job_id == "example-job"
    task_template = request.job.template.template
    assert (
        task_template.service_account
        == "example-runner@example-project.iam.gserviceaccount.com"
    )
    assert len(task_template.volumes) == 1
    assert task_template.volumes[0].name == "gcs-vol"
    assert task_template.volumes[0].gcs.bucket == "example-bucket"
    assert task_template.volumes[0].gcs.read_only is False
    assert len(task_template.containers) == 1
    container = task_template.containers[0]
    assert container.image == "us-docker.pkg.dev/cloudrun/container/job:latest"
    assert len(container.volume_mounts) == 1
    assert container.volume_mounts[0].name == "gcs-vol"
    assert container.volume_mounts[0].mount_path == "/mnt/gcs"
    mock_op.result.assert_called_once_with()

    captured = capsys.readouterr()
    assert captured.err == ""
    assert "Creating job 'example-job' (operation: " in captured.out
    assert f"Resource ID: {expected_job.name}" in captured.out
    assert "Volume Name: gcs-vol" in captured.out
    assert "Mount Path: /mnt/gcs" in captured.out
    assert "example-runner@" not in captured.out


def test_create_job_gcs_volume_already_exists(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with mock.patch.object(
        create_job_gcs_volume.run_v2,
        "JobsClient",
        autospec=True,
        spec_set=True,
    ) as mock_client_cls:
        mock_client = mock_client_cls.return_value
        mock_client.create_job.side_effect = exceptions.AlreadyExists(
            "job already exists"
        )

        create_job_gcs_volume.create_job_gcs_volume(
            "example-project",
            "us-central1",
            "example-job",
            "example-bucket",
            "example-runner@example-project.iam.gserviceaccount.com",
        )

    captured = capsys.readouterr()
    assert captured.out == ""
    lines = captured.err.strip().splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("error: ")
    assert "example-job" in lines[0]
    assert "us-central1" in lines[0]
    assert "example-project" in lines[0]


def test_create_job_gcs_volume_api_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with mock.patch.object(
        create_job_gcs_volume.run_v2,
        "JobsClient",
        autospec=True,
        spec_set=True,
    ) as mock_client_cls:
        mock_client = mock_client_cls.return_value
        mock_client.create_job.side_effect = exceptions.PermissionDenied(
            "missing permission"
        )

        create_job_gcs_volume.create_job_gcs_volume(
            "example-project",
            "us-central1",
            "example-job",
            "example-bucket",
            "example-runner@example-project.iam.gserviceaccount.com",
        )

    captured = capsys.readouterr()
    assert captured.out == ""
    lines = captured.err.strip().splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("error: ")
    assert "example-job" in lines[0]
    assert "us-central1" in lines[0]
    assert "example-project" in lines[0]
