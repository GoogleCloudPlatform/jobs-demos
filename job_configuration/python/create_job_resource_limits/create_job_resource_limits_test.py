from unittest import mock

import create_job_resource_limits
import pytest
from google.api_core import exceptions, operation
from google.cloud import run_v2
from google.longrunning import operations_pb2
from google.protobuf import timestamp_pb2


def test_create_job_resource_limits_success(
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
                        resources=run_v2.ResourceRequirements(
                            limits={"cpu": "2", "memory": "1Gi"},
                        ),
                    )
                ],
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
        create_job_resource_limits.run_v2,
        "JobsClient",
        autospec=True,
        spec_set=True,
    ) as mock_client_cls:
        mock_client = mock_client_cls.return_value
        mock_client.create_job.return_value = mock_op

        create_job_resource_limits.create_job_resource_limits(
            "example-project",
            "us-central1",
            "example-job",
        )

    mock_client_cls.assert_called_once_with()
    mock_client.create_job.assert_called_once()
    request = mock_client.create_job.call_args.kwargs["request"]
    assert isinstance(request, run_v2.CreateJobRequest)
    assert request.parent == "projects/example-project/locations/us-central1"
    assert request.job_id == "example-job"
    containers = request.job.template.template.containers
    assert len(containers) == 1
    assert (
        containers[0].image == "us-docker.pkg.dev/cloudrun/container/job:latest"
    )
    assert dict(containers[0].resources.limits) == {
        "cpu": "2",
        "memory": "1Gi",
    }
    mock_op.result.assert_called_once_with()

    captured = capsys.readouterr()
    assert captured.err == ""
    assert "Creating job 'example-job' (operation: " in captured.out
    assert f"Resource ID: {expected_job.name}" in captured.out
    assert "Cpu Limit: 2" in captured.out
    assert "Memory Limit: 1Gi" in captured.out


def test_create_job_resource_limits_already_exists(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with mock.patch.object(
        create_job_resource_limits.run_v2,
        "JobsClient",
        autospec=True,
        spec_set=True,
    ) as mock_client_cls:
        mock_client = mock_client_cls.return_value
        mock_client.create_job.side_effect = exceptions.AlreadyExists(
            "job already exists"
        )

        create_job_resource_limits.create_job_resource_limits(
            "example-project",
            "us-central1",
            "example-job",
        )

    captured = capsys.readouterr()
    assert captured.out == ""
    lines = captured.err.strip().splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("error: ")
    assert "example-job" in lines[0]
    assert "us-central1" in lines[0]
    assert "example-project" in lines[0]


def test_create_job_resource_limits_api_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with mock.patch.object(
        create_job_resource_limits.run_v2,
        "JobsClient",
        autospec=True,
        spec_set=True,
    ) as mock_client_cls:
        mock_client = mock_client_cls.return_value
        mock_client.create_job.side_effect = exceptions.PermissionDenied(
            "missing permission"
        )

        create_job_resource_limits.create_job_resource_limits(
            "example-project",
            "us-central1",
            "example-job",
        )

    captured = capsys.readouterr()
    assert captured.out == ""
    lines = captured.err.strip().splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("error: ")
    assert "example-job" in lines[0]
    assert "us-central1" in lines[0]
    assert "example-project" in lines[0]
