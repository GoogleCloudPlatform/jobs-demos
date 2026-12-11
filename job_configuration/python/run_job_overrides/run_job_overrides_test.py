from unittest import mock

import pytest
import run_job_overrides
from google.api_core import exceptions, operation
from google.cloud import run_v2
from google.longrunning import operations_pb2
from google.protobuf import timestamp_pb2


def test_run_job_overrides_success(
    capsys: pytest.CaptureFixture[str],
) -> None:
    expected_execution = run_v2.Execution(
        name="projects/example-project/locations/us-central1/jobs/example-job/executions/exec-1",
        create_time=timestamp_pb2.Timestamp(seconds=1700000000),
        succeeded_count=2,
        task_count=2,
        uid="example-uid-123",
    )
    mock_op = mock.create_autospec(
        operation.Operation, instance=True, spec_set=True
    )
    mock_op.operation = operations_pb2.Operation(
        name="projects/example-project/locations/us-central1/operations/op-456"
    )
    mock_op.result.return_value = expected_execution

    with mock.patch.object(
        run_job_overrides.run_v2,
        "JobsClient",
        autospec=True,
        spec_set=True,
    ) as mock_client_cls:
        mock_client = mock_client_cls.return_value
        mock_client.run_job.return_value = mock_op

        run_job_overrides.run_job_overrides(
            "example-project",
            "us-central1",
            "example-job",
        )

    mock_client_cls.assert_called_once_with()
    mock_client.run_job.assert_called_once()
    request = mock_client.run_job.call_args.kwargs["request"]
    assert isinstance(request, run_v2.RunJobRequest)
    assert (
        request.name
        == "projects/example-project/locations/us-central1/jobs/example-job"
    )
    assert request.overrides.task_count == 2
    assert len(request.overrides.container_overrides) == 1
    container_override = request.overrides.container_overrides[0]
    assert list(container_override.args) == ["--example-flag=true"]
    assert len(container_override.env) == 1
    assert container_override.env[0].name == "EXAMPLE_ENV"
    assert container_override.env[0].value == "example-override-value"
    mock_op.result.assert_called_once_with()

    captured = capsys.readouterr()
    assert captured.err == ""
    assert "Running job 'example-job' (operation: " in captured.out
    assert f"Resource ID: {expected_execution.name}" in captured.out
    assert "Succeeded Count: 2" in captured.out
    assert "Task Count: 2" in captured.out
    assert "Uid: example-uid-123" in captured.out


def test_run_job_overrides_not_found(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with mock.patch.object(
        run_job_overrides.run_v2,
        "JobsClient",
        autospec=True,
        spec_set=True,
    ) as mock_client_cls:
        mock_client = mock_client_cls.return_value
        mock_client.run_job.side_effect = exceptions.NotFound("job not found")

        run_job_overrides.run_job_overrides(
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


def test_run_job_overrides_api_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with mock.patch.object(
        run_job_overrides.run_v2,
        "JobsClient",
        autospec=True,
        spec_set=True,
    ) as mock_client_cls:
        mock_client = mock_client_cls.return_value
        mock_client.run_job.side_effect = exceptions.PermissionDenied(
            "missing permission"
        )

        run_job_overrides.run_job_overrides(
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
