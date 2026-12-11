# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Unit tests for the Python gcs_checkpoint Cloud Run job worker."""

from __future__ import annotations

import json
import threading
from unittest import mock

import main
import pytest
from google.api_core import exceptions


class FakeBlob:
    """In-memory stand-in for a Cloud Storage blob."""

    def __init__(self, store: dict[str, str], name: str) -> None:
        self._store = store
        self._name = name

    def download_as_text(self, encoding: str = "utf-8") -> str:
        if self._name not in self._store:
            raise exceptions.NotFound(f"No such object: {self._name}")
        return self._store[self._name]

    def upload_from_string(
        self, data: str, content_type: str = "application/json"
    ) -> None:
        self._store[self._name] = data


def _make_fake_client(store: dict[str, str]) -> mock.MagicMock:
    bucket = mock.MagicMock()
    bucket.blob.side_effect = lambda name: FakeBlob(store, name)
    client = mock.MagicMock()
    client.bucket.return_value = bucket
    return client


def test_validate_task_config_rejects_invalid_bounds() -> None:
    with pytest.raises(ValueError, match="task_count"):
        main.validate_task_config(0, 0, 0, 5)
    with pytest.raises(ValueError, match="task_index"):
        main.validate_task_config(2, 2, 0, 5)
    with pytest.raises(ValueError, match="task_attempt"):
        main.validate_task_config(0, 1, -1, 5)
    with pytest.raises(ValueError, match="total_steps"):
        main.validate_task_config(0, 1, 0, 0)
    with pytest.raises(ValueError, match="fail_at_step"):
        main.validate_task_config(0, 1, 0, 5, fail_at_step=6)


def test_run_task_starts_from_zero_and_completes() -> None:
    store: dict[str, str] = {}
    client = _make_fake_client(store)

    result = main.run_task(
        client,
        checkpoint_bucket="example-bucket",
        checkpoint_prefix="checkpoints/",
        task_index=0,
        task_count=1,
        task_attempt=0,
        total_steps=3,
    )

    assert result == {
        "task_index": 0,
        "task_attempt": 0,
        "completed_step": 3,
        "total_steps": 3,
        "status": "completed",
    }
    assert json.loads(store["checkpoints/task-0.json"]) == result


def test_run_task_fails_at_step_on_attempt_zero_and_resumes_on_retry() -> None:
    store: dict[str, str] = {}
    client = _make_fake_client(store)

    with pytest.raises(RuntimeError, match="Simulated transient failure at step 3"):
        main.run_task(
            client,
            checkpoint_bucket="example-bucket",
            checkpoint_prefix="checkpoints/",
            task_index=1,
            task_count=2,
            task_attempt=0,
            total_steps=5,
            fail_at_step=3,
        )

    saved_before_retry = json.loads(store["checkpoints/task-1.json"])
    assert saved_before_retry == {
        "task_index": 1,
        "task_attempt": 0,
        "completed_step": 2,
        "total_steps": 5,
        "status": "in_progress",
    }

    resumed = main.run_task(
        client,
        checkpoint_bucket="example-bucket",
        checkpoint_prefix="checkpoints/",
        task_index=1,
        task_count=2,
        task_attempt=1,
        total_steps=5,
        fail_at_step=3,
    )

    assert resumed == {
        "task_index": 1,
        "task_attempt": 1,
        "completed_step": 5,
        "total_steps": 5,
        "status": "completed",
    }
    assert json.loads(store["checkpoints/task-1.json"]) == resumed


def test_run_task_flushes_checkpoint_on_sigterm(
    capsys: pytest.CaptureFixture[str],
) -> None:
    store: dict[str, str] = {
        "checkpoints/task-0.json": json.dumps(
            {
                "task_index": 0,
                "task_attempt": 0,
                "completed_step": 2,
                "total_steps": 5,
                "status": "in_progress",
            }
        )
    }
    client = _make_fake_client(store)
    shutdown_event = threading.Event()
    shutdown_event.set()

    with pytest.raises(InterruptedError, match="SIGTERM"):
        main.run_task(
            client,
            checkpoint_bucket="example-bucket",
            checkpoint_prefix="checkpoints/",
            task_index=0,
            task_count=1,
            task_attempt=0,
            total_steps=5,
            shutdown_event=shutdown_event,
        )

    assert json.loads(store["checkpoints/task-0.json"]) == {
        "task_index": 0,
        "task_attempt": 0,
        "completed_step": 2,
        "total_steps": 5,
        "status": "interrupted",
    }
    assert "SIGTERM" in capsys.readouterr().err


def test_run_task_logs_and_reraises_api_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    blob = mock.MagicMock()
    blob.download_as_text.side_effect = exceptions.PermissionDenied("forbidden")
    bucket = mock.MagicMock()
    bucket.blob.return_value = blob
    client = mock.MagicMock()
    client.bucket.return_value = bucket

    with pytest.raises(exceptions.PermissionDenied):
        main.run_task(
            client,
            checkpoint_bucket="example-bucket",
            checkpoint_prefix="checkpoints/",
            task_index=0,
            task_count=1,
            task_attempt=0,
            total_steps=3,
        )

    err_output = capsys.readouterr().err
    assert err_output.startswith("error: ")
    assert "example-bucket" in err_output


def test_main_requires_checkpoint_bucket(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CHECKPOINT_BUCKET", raising=False)
    with pytest.raises(ValueError, match="CHECKPOINT_BUCKET"):
        main.main()
