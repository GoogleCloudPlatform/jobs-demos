from unittest import mock

import pytest
import schedule_job
from google.api_core import exceptions
from google.cloud import scheduler_v1


def test_schedule_job_success(
    capsys: pytest.CaptureFixture[str],
) -> None:
    expected_job = scheduler_v1.Job(
        name=(
            "projects/example-project/locations/us-central1"
            "/jobs/example-scheduler-job"
        ),
        schedule="0 9 * * *",
        state=scheduler_v1.Job.State.ENABLED,
        time_zone="UTC",
    )

    with mock.patch.object(
        schedule_job.scheduler_v1,
        "CloudSchedulerClient",
        autospec=True,
        spec_set=True,
    ) as mock_client_cls:
        mock_client = mock_client_cls.return_value
        mock_client.create_job.return_value = expected_job

        schedule_job.schedule_job(
            "example-project",
            "us-central1",
            "example-scheduler-job",
            "us-central1",
            "example-run-job",
            "example-invoker@example-project.iam.gserviceaccount.com",
        )

    mock_client_cls.assert_called_once_with()
    mock_client.create_job.assert_called_once()
    request = mock_client.create_job.call_args.kwargs["request"]
    assert isinstance(request, scheduler_v1.CreateJobRequest)
    assert request.parent == "projects/example-project/locations/us-central1"
    assert request.job.name == (
        "projects/example-project/locations/us-central1"
        "/jobs/example-scheduler-job"
    )
    assert request.job.schedule == "0 9 * * *"
    assert request.job.time_zone == "UTC"
    assert request.job.http_target.uri == (
        "https://run.googleapis.com/v2/projects/example-project"
        "/locations/us-central1/jobs/example-run-job:run"
    )
    assert request.job.http_target.http_method == scheduler_v1.HttpMethod.POST
    assert (
        request.job.http_target.oauth_token.service_account_email
        == "example-invoker@example-project.iam.gserviceaccount.com"
    )
    assert (
        request.job.http_target.oauth_token.scope
        == "https://www.googleapis.com/auth/cloud-platform"
    )

    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out == (
        f"Resource ID: {expected_job.name}\n"
        "Schedule: 0 9 * * *\n"
        "State: ENABLED\n"
        "Time Zone: UTC\n"
    )
    assert "example-invoker@" not in captured.out


def test_schedule_job_already_exists(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with mock.patch.object(
        schedule_job.scheduler_v1,
        "CloudSchedulerClient",
        autospec=True,
        spec_set=True,
    ) as mock_client_cls:
        mock_client = mock_client_cls.return_value
        mock_client.create_job.side_effect = exceptions.AlreadyExists(
            "job already exists"
        )

        schedule_job.schedule_job(
            "example-project",
            "us-central1",
            "example-scheduler-job",
            "us-central1",
            "example-run-job",
            "example-invoker@example-project.iam.gserviceaccount.com",
        )

    captured = capsys.readouterr()
    assert captured.out == ""
    lines = captured.err.strip().splitlines()
    assert len(lines) == 1
    assert lines[0].startswith("error: ")
    assert "example-scheduler-job" in lines[0]
    assert "us-central1" in lines[0]
    assert "example-project" in lines[0]


def test_schedule_job_propagates_unexpected_error() -> None:
    with mock.patch.object(
        schedule_job.scheduler_v1,
        "CloudSchedulerClient",
        autospec=True,
        spec_set=True,
    ) as mock_client_cls:
        mock_client = mock_client_cls.return_value
        mock_client.create_job.side_effect = exceptions.PermissionDenied(
            "missing permission"
        )

        with pytest.raises(exceptions.PermissionDenied):
            schedule_job.schedule_job(
                "example-project",
                "us-central1",
                "example-scheduler-job",
                "us-central1",
                "example-run-job",
                "example-invoker@example-project.iam.gserviceaccount.com",
            )
