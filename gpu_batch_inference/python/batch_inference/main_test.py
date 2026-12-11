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

"""Unit tests for the Python GPU batch inference Cloud Run job worker."""

from __future__ import annotations

import json
import signal
import threading
import types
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
        self, data: str, content_type: str = "application/x-ndjson"
    ) -> None:
        self._store[self._name] = data


def _make_fake_client(
    buckets: dict[str, dict[str, str]],
) -> mock.MagicMock:
    def _get_bucket(bucket_name: str) -> mock.MagicMock:
        store = buckets.setdefault(bucket_name, {})
        bucket = mock.MagicMock()
        bucket.blob.side_effect = lambda name: FakeBlob(store, name)
        return bucket

    client = mock.MagicMock()
    client.bucket.side_effect = _get_bucket
    return client


def test_partition_items_shards_deterministically() -> None:
    items = [{"id": str(i), "prompt": f"prompt {i}"} for i in range(5)]

    shard_0 = main.partition_items(items, task_index=0, task_count=2)
    shard_1 = main.partition_items(items, task_index=1, task_count=2)

    assert [item["id"] for item in shard_0] == ["0", "2", "4"]
    assert [item["id"] for item in shard_1] == ["1", "3"]


def test_partition_items_rejects_invalid_bounds() -> None:
    with pytest.raises(ValueError, match="task_count"):
        main.partition_items([], task_index=0, task_count=0)
    with pytest.raises(ValueError, match="task_index"):
        main.partition_items([], task_index=2, task_count=2)
    with pytest.raises(ValueError, match="task_index"):
        main.partition_items([], task_index=-1, task_count=2)


def test_select_device_falls_back_to_cpu_without_torch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raise_import_error(name: str) -> types.ModuleType:
        raise ImportError(name)

    monkeypatch.setattr(main.importlib, "import_module", _raise_import_error)
    assert main.select_device() == "cpu"


def test_select_device_detects_cuda_when_available(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_torch = types.SimpleNamespace(
        cuda=types.SimpleNamespace(is_available=lambda: True)
    )
    monkeypatch.setattr(main.importlib, "import_module", lambda _name: fake_torch)
    assert main.select_device() == "cuda"


def test_select_device_returns_cpu_when_cuda_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_torch = types.SimpleNamespace(
        cuda=types.SimpleNamespace(is_available=lambda: False)
    )
    monkeypatch.setattr(main.importlib, "import_module", lambda _name: fake_torch)
    assert main.select_device() == "cpu"


def test_score_batch_cpu_returns_deterministic_scores() -> None:
    items = [
        {"id": "p1", "prompt": "Summarize quarterly metrics?"},
        {"id": "p2", "prompt": "List Cloud Run GPU regions."},
    ]

    first = main.score_batch(items, device="cpu")
    second = main.score_batch(items, device="cpu")

    assert first == second
    assert len(first) == 2
    assert first[0]["id"] == "p1"
    assert first[0]["device"] == "cpu"
    assert first[0]["token_count"] == 3
    assert 0.0 < first[0]["score"] < 1.0
    assert main.score_batch([], device="cpu") == []


def test_score_batch_cuda_uses_torch_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _FakeTensor:
        def __init__(self, values: list[float]) -> None:
            self._values = values

        def detach(self) -> _FakeTensor:
            return self

        def cpu(self) -> _FakeTensor:
            return self

        def tolist(self) -> list[float]:
            return self._values

    fake_torch = types.SimpleNamespace(
        float32="float32",
        tensor=lambda data, dtype=None, device=None: (data, dtype, device),
        matmul=lambda features, weights: _FakeTensor([0.75] * len(features[0])),
        sigmoid=lambda tensor: tensor,
    )
    monkeypatch.setattr(main.importlib, "import_module", lambda _name: fake_torch)

    results = main.score_batch([{"id": "gpu-1", "prompt": "Hello GPU"}], device="cuda")

    assert results == [
        {
            "id": "gpu-1",
            "device": "cuda",
            "token_count": 2,
            "score": 0.75,
        }
    ]


def test_run_batch_inference_reads_shards_and_writes_jsonl(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(main, "select_device", lambda: "cpu")
    input_lines = "\n".join(
        json.dumps({"id": f"item-{i}", "prompt": f"Analyze item {i}"})
        for i in range(4)
    )
    buckets = {
        "example-private-input": {"prompts/batch.jsonl": input_lines},
        "example-private-output": {},
    }
    client = _make_fake_client(buckets)

    summary = main.run_batch_inference(
        client,
        input_bucket="example-private-input",
        input_object="prompts/batch.jsonl",
        output_bucket="example-private-output",
        output_prefix="results",
        task_index=1,
        task_count=2,
        batch_size=1,
    )

    assert summary == {
        "task_index": 1,
        "task_count": 2,
        "device": "cpu",
        "processed_count": 2,
        "output_object": "results/task-1.jsonl",
        "status": "completed",
    }

    written = buckets["example-private-output"]["results/task-1.jsonl"]
    records = [json.loads(line) for line in written.splitlines()]
    assert [record["id"] for record in records] == ["item-1", "item-3"]

    stdout = capsys.readouterr().out
    assert "results/task-1.jsonl" in stdout
    assert "example-private-input" not in stdout
    assert "example-private-output" not in stdout


def test_run_batch_inference_flushes_partial_results_on_sigterm(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(main, "select_device", lambda: "cpu")
    input_lines = "\n".join(
        json.dumps({"id": f"item-{i}", "prompt": f"Prompt {i}"})
        for i in range(4)
    )
    buckets = {
        "example-private-input": {"prompts/batch.jsonl": input_lines},
        "example-private-output": {},
    }
    client = _make_fake_client(buckets)
    shutdown_event = threading.Event()

    original_score_batch = main.score_batch

    def _score_then_interrupt(
        batch: list[dict[str, str]], device: str
    ) -> list[dict[str, object]]:
        result = original_score_batch(batch, device)
        shutdown_event.set()
        return result

    monkeypatch.setattr(main, "score_batch", _score_then_interrupt)

    with pytest.raises(InterruptedError, match="SIGTERM"):
        main.run_batch_inference(
            client,
            input_bucket="example-private-input",
            input_object="prompts/batch.jsonl",
            output_bucket="example-private-output",
            output_prefix="results/",
            task_index=0,
            task_count=1,
            batch_size=2,
            shutdown_event=shutdown_event,
        )

    flushed = buckets["example-private-output"]["results/task-0.jsonl"]
    records = [json.loads(line) for line in flushed.splitlines()]
    assert [record["id"] for record in records] == ["item-0", "item-1"]

    stderr = capsys.readouterr().err
    assert "SIGTERM" in stderr
    assert "example-private-input" not in stderr
    assert "example-private-output" not in stderr


def test_run_batch_inference_logs_without_bucket_name_on_api_error(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(main, "select_device", lambda: "cpu")
    blob = mock.MagicMock()
    blob.download_as_text.side_effect = exceptions.PermissionDenied("denied")
    bucket = mock.MagicMock()
    bucket.blob.return_value = blob
    client = mock.MagicMock()
    client.bucket.return_value = bucket

    with pytest.raises(exceptions.PermissionDenied):
        main.run_batch_inference(
            client,
            input_bucket="secret-input-bucket",
            input_object="prompts.jsonl",
            output_bucket="secret-output-bucket",
            output_prefix="results/",
            task_index=0,
            task_count=1,
        )

    stderr = capsys.readouterr().err
    assert stderr.startswith("error: ")
    assert "secret-input-bucket" not in stderr
    assert "secret-output-bucket" not in stderr


def test_main_exits_zero_on_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INPUT_BUCKET", "example-in")
    monkeypatch.setenv("INPUT_OBJECT", "prompts.jsonl")
    monkeypatch.setenv("OUTPUT_BUCKET", "example-out")
    monkeypatch.setenv("OUTPUT_PREFIX", "out/")
    monkeypatch.setenv("STORAGE_API_ENDPOINT", "https://storage.us-central1.rep.googleapis.com")
    monkeypatch.setenv("CLOUD_RUN_TASK_INDEX", "0")
    monkeypatch.setenv("CLOUD_RUN_TASK_COUNT", "1")
    monkeypatch.setenv("BATCH_SIZE", "8")

    fake_client = mock.MagicMock()
    storage_client_cls = mock.MagicMock(return_value=fake_client)
    run_mock = mock.MagicMock(return_value={"status": "completed"})

    monkeypatch.setattr(main.storage, "Client", storage_client_cls)
    monkeypatch.setattr(main, "run_batch_inference", run_mock)

    main.main()

    storage_client_cls.assert_called_once_with(
        client_options={
            "api_endpoint": "https://storage.us-central1.rep.googleapis.com"
        }
    )
    run_mock.assert_called_once()
    assert run_mock.call_args.kwargs["batch_size"] == 8


def test_main_exits_one_when_required_env_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("INPUT_BUCKET", raising=False)
    monkeypatch.delenv("INPUT_OBJECT", raising=False)
    monkeypatch.delenv("OUTPUT_BUCKET", raising=False)

    with pytest.raises(SystemExit) as exc_info:
        main.main()

    assert exc_info.value.code == 1


def test_main_exits_one_on_terminal_failure_and_restores_sigterm(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("INPUT_BUCKET", "example-in")
    monkeypatch.setenv("INPUT_OBJECT", "prompts.jsonl")
    monkeypatch.setenv("OUTPUT_BUCKET", "example-out")
    monkeypatch.delenv("STORAGE_API_ENDPOINT", raising=False)

    previous_handler = signal.getsignal(signal.SIGTERM)
    monkeypatch.setattr(main.storage, "Client", mock.MagicMock())
    monkeypatch.setattr(
        main,
        "run_batch_inference",
        mock.MagicMock(side_effect=RuntimeError("inference error")),
    )

    with pytest.raises(SystemExit) as exc_info:
        main.main()

    assert exc_info.value.code == 1
    assert signal.getsignal(signal.SIGTERM) == previous_handler
