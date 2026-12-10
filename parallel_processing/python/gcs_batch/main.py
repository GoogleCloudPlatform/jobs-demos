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

"""Cloud Run job worker that shards and processes a Cloud Storage text file."""

# [START cloudrun_jobs_parallel_processing_gcs_batch]
from __future__ import annotations

import hashlib
import json
import math
import os
import sys

from google.api_core import exceptions
from google.api_core.client_options import ClientOptions

from google.cloud import storage


def compute_shard(
    lines: list[str], task_index: int, task_count: int
) -> list[str]:
    """Returns the slice of lines assigned to the given Cloud Run job task."""
    if task_count < 1:
        raise ValueError(f"task_count must be >= 1, got {task_count}")
    if task_index < 0 or task_index >= task_count:
        raise ValueError(
            f"task_index must be in [0, {task_count}), got {task_index}"
        )
    if not lines:
        return []
    chunk_size = math.ceil(len(lines) / task_count)
    start = chunk_size * task_index
    return lines[start : start + chunk_size]


def process_lines(lines: list[str]) -> tuple[int, str]:
    """Hashes each line with SHA-256 and returns (count, last_digest)."""
    last_digest = ""
    for line in lines:
        last_digest = hashlib.sha256(line.encode("utf-8")).hexdigest()
    return len(lines), last_digest


def build_storage_client(api_endpoint: str | None = None) -> storage.Client:
    """Builds a Cloud Storage client with an optional custom API endpoint."""
    if api_endpoint:
        return storage.Client(
            client_options=ClientOptions(api_endpoint=api_endpoint)
        )
    return storage.Client()


def run_task(
    client: storage.Client,
    input_bucket: str,
    input_file: str,
    output_prefix: str,
    task_index: int,
    task_count: int,
) -> None:
    """Downloads the input object, processes this task's shard, and writes summary JSON."""
    bucket = client.bucket(input_bucket)
    output_name = f"{output_prefix}task-{task_index}.json"

    try:
        raw = bucket.blob(input_file).download_as_text(encoding="utf-8")
        lines = [line for line in raw.splitlines() if line]
        shard = compute_shard(lines, task_index, task_count)
        count, last_digest = process_lines(shard)

        result = {
            "task_index": task_index,
            "task_count": task_count,
            "lines_processed": count,
            "last_digest": last_digest,
        }
        bucket.blob(output_name).upload_from_string(
            json.dumps(result), content_type="application/json"
        )
    except exceptions.NotFound as err:
        print(
            f"error: object '{input_file}' not found in bucket '{input_bucket}': "
            f"{err.message}",
            file=sys.stderr,
        )
        raise
    except exceptions.GoogleAPICallError as err:
        print(
            f"error: failed to process 'gs://{input_bucket}/{input_file}': "
            f"{err.message}",
            file=sys.stderr,
        )
        raise

    print(
        f"Task {task_index}/{task_count}: processed {count} line(s) from "
        f"gs://{input_bucket}/{input_file} -> gs://{input_bucket}/{output_name}"
    )
# [END cloudrun_jobs_parallel_processing_gcs_batch]


def main() -> None:
    input_bucket = os.environ.get("INPUT_BUCKET", "").strip()
    if not input_bucket:
        raise ValueError("INPUT_BUCKET environment variable is required")

    input_file = os.environ.get("INPUT_FILE", "input_file.txt")
    output_prefix = os.environ.get("OUTPUT_PREFIX", "results/")
    api_endpoint = os.environ.get("STORAGE_API_ENDPOINT", "").strip() or None
    task_index = int(os.environ.get("CLOUD_RUN_TASK_INDEX", "0"))
    task_count = int(os.environ.get("CLOUD_RUN_TASK_COUNT", "1"))

    client = build_storage_client(api_endpoint)
    run_task(client, input_bucket, input_file, output_prefix, task_index, task_count)


if __name__ == "__main__":
    try:
        main()
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        raise SystemExit(1) from err
    except exceptions.GoogleAPICallError as err:
        raise SystemExit(1) from err
