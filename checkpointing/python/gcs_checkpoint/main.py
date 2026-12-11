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

"""Cloud Run job worker that checkpoints per-step progress to Cloud Storage."""

# [START cloudrun_jobs_checkpointing_gcs_checkpoint]
from __future__ import annotations

import json
import os
import signal
import sys
import threading
from typing import Any

from google.api_core import exceptions
from google.cloud import storage


def validate_task_config(
    task_index: int,
    task_count: int,
    task_attempt: int,
    total_steps: int,
    fail_at_step: int | None = None,
) -> None:
    """Validates Cloud Run task environment bounds and step parameters."""
    if task_count < 1:
        raise ValueError(f"task_count must be >= 1, got {task_count}")
    if task_index < 0 or task_index >= task_count:
        raise ValueError(
            f"task_index must be in [0, {task_count}), got {task_index}"
        )
    if task_attempt < 0:
        raise ValueError(f"task_attempt must be >= 0, got {task_attempt}")
    if total_steps < 1:
        raise ValueError(f"total_steps must be >= 1, got {total_steps}")
    if fail_at_step is not None and (
        fail_at_step < 1 or fail_at_step > total_steps
    ):
        raise ValueError(
            f"fail_at_step must be in [1, {total_steps}], got {fail_at_step}"
        )


def load_checkpoint(bucket: storage.Bucket, object_name: str) -> int:
    """Loads the last completed step from Cloud Storage, or 0 if no checkpoint exists."""
    try:
        raw = bucket.blob(object_name).download_as_text(encoding="utf-8")
    except exceptions.NotFound:
        return 0
    payload = json.loads(raw)
    return int(payload.get("completed_step", 0))


def save_checkpoint(
    bucket: storage.Bucket,
    object_name: str,
    *,
    task_index: int,
    task_attempt: int,
    completed_step: int,
    total_steps: int,
    status: str,
) -> dict[str, Any]:
    """Persists the current task checkpoint JSON to Cloud Storage."""
    payload: dict[str, Any] = {
        "task_index": task_index,
        "task_attempt": task_attempt,
        "completed_step": completed_step,
        "total_steps": total_steps,
        "status": status,
    }
    bucket.blob(object_name).upload_from_string(
        json.dumps(payload), content_type="application/json"
    )
    return payload


def run_task(
    client: storage.Client,
    *,
    checkpoint_bucket: str,
    checkpoint_prefix: str,
    task_index: int,
    task_count: int,
    task_attempt: int,
    total_steps: int,
    fail_at_step: int | None = None,
    shutdown_event: threading.Event | None = None,
) -> dict[str, Any]:
    """Resumes from the latest checkpoint, runs remaining steps, and persists progress."""
    validate_task_config(
        task_index, task_count, task_attempt, total_steps, fail_at_step
    )

    bucket = client.bucket(checkpoint_bucket)
    object_name = f"{checkpoint_prefix}task-{task_index}.json"

    try:
        completed_step = load_checkpoint(bucket, object_name)
        if completed_step >= total_steps:
            print(
                f"Task {task_index}/{task_count} (attempt {task_attempt}): "
                f"already completed ({completed_step}/{total_steps}) at "
                f"gs://{checkpoint_bucket}/{object_name}"
            )
            return {
                "task_index": task_index,
                "task_attempt": task_attempt,
                "completed_step": completed_step,
                "total_steps": total_steps,
                "status": "completed",
            }

        print(
            f"Task {task_index}/{task_count} (attempt {task_attempt}): "
            f"resuming from step {completed_step}/{total_steps}"
        )

        last_payload: dict[str, Any] = {
            "task_index": task_index,
            "task_attempt": task_attempt,
            "completed_step": completed_step,
            "total_steps": total_steps,
            "status": "in_progress",
        }

        for step in range(completed_step + 1, total_steps + 1):
            if shutdown_event is not None and shutdown_event.is_set():
                save_checkpoint(
                    bucket,
                    object_name,
                    task_index=task_index,
                    task_attempt=task_attempt,
                    completed_step=completed_step,
                    total_steps=total_steps,
                    status="interrupted",
                )
                print(
                    f"error: task {task_index} interrupted by SIGTERM after "
                    f"step {completed_step}/{total_steps}; flushed checkpoint to "
                    f"gs://{checkpoint_bucket}/{object_name}",
                    file=sys.stderr,
                )
                raise InterruptedError(
                    f"Task {task_index} interrupted by SIGTERM after step {completed_step}"
                )

            if (
                fail_at_step is not None
                and step == fail_at_step
                and task_attempt == 0
            ):
                print(
                    f"error: task {task_index} simulated transient failure at "
                    f"step {step} on attempt {task_attempt} (checkpoint saved at "
                    f"step {completed_step})",
                    file=sys.stderr,
                )
                raise RuntimeError(
                    f"Simulated transient failure at step {step} on attempt {task_attempt}"
                )

            completed_step = step
            status = "completed" if completed_step == total_steps else "in_progress"
            last_payload = save_checkpoint(
                bucket,
                object_name,
                task_index=task_index,
                task_attempt=task_attempt,
                completed_step=completed_step,
                total_steps=total_steps,
                status=status,
            )
            print(
                f"Task {task_index}/{task_count} (attempt {task_attempt}): "
                f"saved step {completed_step}/{total_steps} ({status}) to "
                f"gs://{checkpoint_bucket}/{object_name}"
            )

        return last_payload
    except exceptions.GoogleAPICallError as err:
        print(
            f"error: failed to access checkpoint "
            f"'gs://{checkpoint_bucket}/{object_name}': {err}",
            file=sys.stderr,
        )
        raise
# [END cloudrun_jobs_checkpointing_gcs_checkpoint]


def main() -> None:
    checkpoint_bucket = os.environ.get("CHECKPOINT_BUCKET", "").strip()
    if not checkpoint_bucket:
        raise ValueError("CHECKPOINT_BUCKET environment variable is required")

    checkpoint_prefix = os.environ.get("CHECKPOINT_PREFIX", "checkpoints/")
    total_steps = int(os.environ.get("TOTAL_STEPS", "5"))
    raw_fail_at_step = os.environ.get("FAIL_AT_STEP", "").strip()
    fail_at_step = int(raw_fail_at_step) if raw_fail_at_step else None
    task_index = int(os.environ.get("CLOUD_RUN_TASK_INDEX", "0"))
    task_count = int(os.environ.get("CLOUD_RUN_TASK_COUNT", "1"))
    task_attempt = int(os.environ.get("CLOUD_RUN_TASK_ATTEMPT", "0"))

    shutdown_event = threading.Event()

    def _handle_sigterm(_signum: int, _frame: Any) -> None:
        shutdown_event.set()

    previous_handler = signal.signal(signal.SIGTERM, _handle_sigterm)
    try:
        client = storage.Client()
        run_task(
            client,
            checkpoint_bucket=checkpoint_bucket,
            checkpoint_prefix=checkpoint_prefix,
            task_index=task_index,
            task_count=task_count,
            task_attempt=task_attempt,
            total_steps=total_steps,
            fail_at_step=fail_at_step,
            shutdown_event=shutdown_event,
        )
    finally:
        signal.signal(signal.SIGTERM, previous_handler)


if __name__ == "__main__":
    main()
