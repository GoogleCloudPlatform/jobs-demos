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

"""Cloud Run job worker for sharded GPU batch inference with Cloud Storage."""

# [START cloudrun_jobs_gpu_batch_inference]
from __future__ import annotations

import importlib
import json
import os
import signal
import sys
import threading
from collections.abc import Sequence
from typing import Any

import numpy as np
from google.api_core import exceptions
from google.cloud import storage


def select_device() -> str:
    """Returns 'cuda' when PyTorch detects a GPU, otherwise falls back to 'cpu'."""
    try:
        torch = importlib.import_module("torch")
    except ImportError:
        return "cpu"

    if hasattr(torch, "cuda") and torch.cuda.is_available():
        return "cuda"
    return "cpu"


def partition_items(
    items: Sequence[dict[str, Any]],
    task_index: int,
    task_count: int,
) -> list[dict[str, Any]]:
    """Deterministically assigns items to a Cloud Run job task shard."""
    if task_count < 1:
        raise ValueError(f"task_count must be >= 1, got {task_count}")
    if task_index < 0 or task_index >= task_count:
        raise ValueError(
            f"task_index must be in [0, {task_count}), got {task_index}"
        )

    return [
        item for idx, item in enumerate(items) if idx % task_count == task_index
    ]


def _extract_features(items: Sequence[dict[str, Any]]) -> list[list[float]]:
    """Builds fixed-width numeric features for each prompt item."""
    features: list[list[float]] = []
    for item in items:
        prompt = str(item.get("prompt", ""))
        tokens = prompt.split()
        char_count = float(len(prompt))
        token_count = float(len(tokens))
        upper_count = float(sum(1 for ch in prompt if ch.isupper()))
        question_count = float(prompt.count("?"))
        features.append(
            [char_count, token_count, upper_count, question_count]
        )
    return features


def score_batch(
    items: Sequence[dict[str, Any]],
    device: str,
) -> list[dict[str, Any]]:
    """Scores a batch of prompt items on CUDA when available or NumPy on CPU."""
    if not items:
        return []

    weights = [0.01, 0.25, 0.05, 0.15]
    raw_features = _extract_features(items)

    if device == "cuda":
        torch = importlib.import_module("torch")
        feature_tensor = torch.tensor(
            raw_features, dtype=torch.float32, device="cuda"
        )
        weight_tensor = torch.tensor(
            weights, dtype=torch.float32, device="cuda"
        )
        logits = torch.matmul(feature_tensor, weight_tensor)
        scores = torch.sigmoid(logits).detach().cpu().tolist()
    else:
        feature_matrix = np.asarray(raw_features, dtype=np.float32)
        weight_vector = np.asarray(weights, dtype=np.float32)
        logits = feature_matrix @ weight_vector
        scores = (1.0 / (1.0 + np.exp(-logits))).tolist()

    results: list[dict[str, Any]] = []
    for item, score in zip(items, scores):
        prompt = str(item.get("prompt", ""))
        results.append(
            {
                "id": str(item.get("id", "")),
                "device": device,
                "token_count": len(prompt.split()),
                "score": round(float(score), 6),
            }
        )
    return results


def run_batch_inference(
    client: storage.Client,
    *,
    input_bucket: str,
    input_object: str,
    output_bucket: str,
    output_prefix: str,
    task_index: int,
    task_count: int,
    batch_size: int = 16,
    shutdown_event: threading.Event | None = None,
) -> dict[str, Any]:
    """Reads sharded JSONL prompts, runs batch inference, and writes JSONL results."""
    if batch_size < 1:
        raise ValueError(f"batch_size must be >= 1, got {batch_size}")

    normalized_prefix = (
        output_prefix
        if not output_prefix or output_prefix.endswith("/")
        else f"{output_prefix}/"
    )
    output_object = f"{normalized_prefix}task-{task_index}.jsonl"
    device = select_device()

    try:
        raw_jsonl = (
            client.bucket(input_bucket)
            .blob(input_object)
            .download_as_text(encoding="utf-8")
        )
        all_items = [
            json.loads(line)
            for line in raw_jsonl.splitlines()
            if line.strip()
        ]
        shard = partition_items(all_items, task_index, task_count)

        results: list[dict[str, Any]] = []
        interrupted = False
        for start in range(0, len(shard), batch_size):
            if shutdown_event is not None and shutdown_event.is_set():
                interrupted = True
                break
            batch = shard[start : start + batch_size]
            results.extend(score_batch(batch, device))

        serialized = "\n".join(json.dumps(record) for record in results)
        if serialized:
            serialized += "\n"

        client.bucket(output_bucket).blob(output_object).upload_from_string(
            serialized, content_type="application/x-ndjson"
        )

        if interrupted:
            print(
                f"error: task {task_index}/{task_count} ({device}) interrupted "
                f"by SIGTERM; flushed {len(results)}/{len(shard)} items to "
                f"{output_object}",
                file=sys.stderr,
            )
            raise InterruptedError(
                f"Task {task_index} interrupted by SIGTERM after "
                f"{len(results)} items"
            )

        print(
            f"Task {task_index}/{task_count} ({device}): processed "
            f"{len(results)} items -> {output_object}"
        )
        return {
            "task_index": task_index,
            "task_count": task_count,
            "device": device,
            "processed_count": len(results),
            "output_object": output_object,
            "status": "completed",
        }
    except exceptions.GoogleAPICallError as err:
        print(
            f"error: Cloud Storage operation failed for task {task_index} "
            f"({output_object}): {err}",
            file=sys.stderr,
        )
        raise
# [END cloudrun_jobs_gpu_batch_inference]


def main() -> None:
    """Entry point for the Cloud Run batch inference job container."""
    input_bucket = os.environ.get("INPUT_BUCKET", "").strip()
    input_object = os.environ.get("INPUT_OBJECT", "").strip()
    output_bucket = os.environ.get("OUTPUT_BUCKET", "").strip()
    output_prefix = os.environ.get("OUTPUT_PREFIX", "results/").strip()
    storage_api_endpoint = os.environ.get("STORAGE_API_ENDPOINT", "").strip()

    if not input_bucket or not input_object or not output_bucket:
        print(
            "error: INPUT_BUCKET, INPUT_OBJECT, and OUTPUT_BUCKET "
            "environment variables are required",
            file=sys.stderr,
        )
        sys.exit(1)

    try:
        task_index = int(os.environ.get("CLOUD_RUN_TASK_INDEX", "0"))
        task_count = int(os.environ.get("CLOUD_RUN_TASK_COUNT", "1"))
        batch_size = int(os.environ.get("BATCH_SIZE", "16"))
    except ValueError as err:
        print(f"error: invalid numeric environment variable: {err}", file=sys.stderr)
        sys.exit(1)

    shutdown_event = threading.Event()

    def _handle_sigterm(_signum: int, _frame: Any) -> None:
        shutdown_event.set()

    previous_handler = signal.signal(signal.SIGTERM, _handle_sigterm)
    try:
        client_options = (
            {"api_endpoint": storage_api_endpoint}
            if storage_api_endpoint
            else None
        )
        client = storage.Client(client_options=client_options)
        run_batch_inference(
            client,
            input_bucket=input_bucket,
            input_object=input_object,
            output_bucket=output_bucket,
            output_prefix=output_prefix,
            task_index=task_index,
            task_count=task_count,
            batch_size=batch_size,
            shutdown_event=shutdown_event,
        )
    except (
        ValueError,
        InterruptedError,
        json.JSONDecodeError,
        exceptions.GoogleAPICallError,
        OSError,
        RuntimeError,
    ) as err:
        print(f"error: batch inference failed: {err}", file=sys.stderr)
        sys.exit(1)
    finally:
        signal.signal(signal.SIGTERM, previous_handler)


if __name__ == "__main__":
    main()
