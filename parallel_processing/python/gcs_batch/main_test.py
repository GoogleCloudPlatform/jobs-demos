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

"""Unit tests for the Python gcs_batch Cloud Run job worker."""

from __future__ import annotations

import hashlib
import json
from unittest import mock

import main
import pytest
from google.api_core import exceptions


def test_compute_shard_partitions_lines_evenly() -> None:
    lines = [f"line-{i}" for i in range(10)]
    assert main.compute_shard(lines, 0, 2) == lines[:5]
    assert main.compute_shard(lines, 1, 2) == lines[5:]


def test_compute_shard_handles_uneven_and_empty_inputs() -> None:
    lines = ["a", "b", "c"]
    assert main.compute_shard(lines, 0, 2) == ["a", "b"]
    assert main.compute_shard(lines, 1, 2) == ["c"]
    assert main.compute_shard([], 0, 2) == []


def test_compute_shard_rejects_invalid_task_bounds() -> None:
    with pytest.raises(ValueError, match="task_count"):
        main.compute_shard(["a"], 0, 0)
    with pytest.raises(ValueError, match="task_index"):
        main.compute_shard(["a"], 2, 2)


def test_process_lines_computes_sha256_digest() -> None:
    count, digest = main.process_lines(["record-01", "record-02"])
    assert count == 2
    assert digest == hashlib.sha256(b"record-02").hexdigest()


def test_run_task_downloads_shards_and_uploads_json(
    capsys: pytest.CaptureFixture[str],
) -> None:
    input_blob = mock.MagicMock()
    input_blob.download_as_text.return_value = "alpha\nbeta\ngamma\ndelta\n"
    output_blob = mock.MagicMock()

    bucket = mock.MagicMock()
    bucket.blob.side_effect = lambda name: (
        input_blob if name == "input.txt" else output_blob
    )
    client = mock.MagicMock()
    client.bucket.return_value = bucket

    main.run_task(client, "example-bucket", "input.txt", "results/", 1, 2)

    output_blob.upload_from_string.assert_called_once()
    uploaded = json.loads(output_blob.upload_from_string.call_args.args[0])
    assert uploaded == {
        "task_index": 1,
        "task_count": 2,
        "lines_processed": 2,
        "last_digest": hashlib.sha256(b"delta").hexdigest(),
    }
    assert "processed 2 line(s)" in capsys.readouterr().out


def test_run_task_logs_and_reraises_not_found(
    capsys: pytest.CaptureFixture[str],
) -> None:
    input_blob = mock.MagicMock()
    input_blob.download_as_text.side_effect = exceptions.NotFound("missing")
    bucket = mock.MagicMock()
    bucket.blob.return_value = input_blob
    client = mock.MagicMock()
    client.bucket.return_value = bucket

    with pytest.raises(exceptions.NotFound):
        main.run_task(client, "example-bucket", "missing.txt", "results/", 0, 1)

    err_output = capsys.readouterr().err
    assert err_output.startswith("error: ")
    assert "missing.txt" in err_output
    assert "example-bucket" in err_output


def test_build_storage_client_passes_custom_endpoint() -> None:
    with mock.patch("main.storage.Client") as mock_client:
        main.build_storage_client("https://storage.us-central1.rep.googleapis.com")
        opts = mock_client.call_args.kwargs["client_options"]
        assert opts.api_endpoint == "https://storage.us-central1.rep.googleapis.com"


def test_main_requires_input_bucket(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("INPUT_BUCKET", raising=False)
    with pytest.raises(ValueError, match="INPUT_BUCKET"):
        main.main()
