// Copyright 2026 Google LLC
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//      http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

// [START cloudrun_jobs_checkpointing_gcs_checkpoint]
import {pathToFileURL} from 'node:url';
import {Storage} from '@google-cloud/storage';

export function validateTaskConfig({
  checkpointBucket,
  taskIndex,
  taskCount,
  taskAttempt,
  totalSteps,
  failAtStep,
}) {
  if (!checkpointBucket) {
    throw new Error('CHECKPOINT_BUCKET environment variable is required');
  }
  if (!Number.isInteger(taskCount) || taskCount < 1) {
    throw new RangeError(`taskCount must be >= 1, got ${taskCount}`);
  }
  if (!Number.isInteger(taskIndex) || taskIndex < 0 || taskIndex >= taskCount) {
    throw new RangeError(
      `taskIndex must be in [0, ${taskCount}), got ${taskIndex}`
    );
  }
  if (!Number.isInteger(taskAttempt) || taskAttempt < 0) {
    throw new RangeError(`taskAttempt must be >= 0, got ${taskAttempt}`);
  }
  if (!Number.isInteger(totalSteps) || totalSteps < 1) {
    throw new RangeError(`totalSteps must be >= 1, got ${totalSteps}`);
  }
  if (
    failAtStep !== undefined &&
    (!Number.isInteger(failAtStep) || failAtStep < 1 || failAtStep > totalSteps)
  ) {
    throw new RangeError(
      `failAtStep must be in [1, ${totalSteps}], got ${failAtStep}`
    );
  }
}

export async function loadCheckpoint(bucket, objectName) {
  try {
    const [rawBuffer] = await bucket.file(objectName).download();
    const payload = JSON.parse(rawBuffer.toString('utf8'));
    return Number.parseInt(String(payload.completed_step ?? 0), 10);
  } catch (err) {
    if (err.code === 404) {
      return 0;
    }
    throw err;
  }
}

export async function saveCheckpoint(
  bucket,
  objectName,
  {taskIndex, taskAttempt, completedStep, totalSteps, status}
) {
  const payload = {
    task_index: taskIndex,
    task_attempt: taskAttempt,
    completed_step: completedStep,
    total_steps: totalSteps,
    status,
  };
  await bucket
    .file(objectName)
    .save(JSON.stringify(payload), {contentType: 'application/json'});
  return payload;
}

export async function runTask(
  storage,
  {
    checkpointBucket,
    checkpointPrefix,
    taskIndex,
    taskCount,
    taskAttempt,
    totalSteps,
    failAtStep,
    signal,
  }
) {
  validateTaskConfig({
    checkpointBucket,
    taskIndex,
    taskCount,
    taskAttempt,
    totalSteps,
    failAtStep,
  });

  const bucket = storage.bucket(checkpointBucket);
  const objectName = `${checkpointPrefix}task-${taskIndex}.json`;

  try {
    let completedStep = await loadCheckpoint(bucket, objectName);
    if (completedStep >= totalSteps) {
      console.log(
        `Task ${taskIndex}/${taskCount} (attempt ${taskAttempt}): ` +
          `already completed (${completedStep}/${totalSteps}) at ` +
          `gs://${checkpointBucket}/${objectName}`
      );
      return {
        task_index: taskIndex,
        task_attempt: taskAttempt,
        completed_step: completedStep,
        total_steps: totalSteps,
        status: 'completed',
      };
    }

    console.log(
      `Task ${taskIndex}/${taskCount} (attempt ${taskAttempt}): ` +
        `resuming from step ${completedStep}/${totalSteps}`
    );

    let lastPayload = {
      task_index: taskIndex,
      task_attempt: taskAttempt,
      completed_step: completedStep,
      total_steps: totalSteps,
      status: 'in_progress',
    };

    for (let step = completedStep + 1; step <= totalSteps; step += 1) {
      if (signal?.aborted) {
        await saveCheckpoint(bucket, objectName, {
          taskIndex,
          taskAttempt,
          completedStep,
          totalSteps,
          status: 'interrupted',
        });
        const err = new Error(
          `Task ${taskIndex} interrupted by SIGTERM after step ${completedStep}`
        );
        console.error(
          `error: ${err.message}; flushed checkpoint to ` +
            `gs://${checkpointBucket}/${objectName}`
        );
        throw err;
      }

      if (failAtStep !== undefined && step === failAtStep && taskAttempt === 0) {
        const err = new Error(
          `Simulated transient failure at step ${step} on attempt ${taskAttempt}`
        );
        console.error(
          `error: ${err.message} (checkpoint saved at step ${completedStep})`
        );
        throw err;
      }

      completedStep = step;
      const status = completedStep === totalSteps ? 'completed' : 'in_progress';
      lastPayload = await saveCheckpoint(bucket, objectName, {
        taskIndex,
        taskAttempt,
        completedStep,
        totalSteps,
        status,
      });
      console.log(
        `Task ${taskIndex}/${taskCount} (attempt ${taskAttempt}): ` +
          `saved step ${completedStep}/${totalSteps} (${status}) to ` +
          `gs://${checkpointBucket}/${objectName}`
      );
    }

    return lastPayload;
  } catch (err) {
    if (err.code) {
      console.error(
        `error: failed to access checkpoint ` +
          `'gs://${checkpointBucket}/${objectName}': ${err.message}`
      );
    }
    throw err;
  }
}
// [END cloudrun_jobs_checkpointing_gcs_checkpoint]

export async function main(env = process.env) {
  const checkpointBucket = (env.CHECKPOINT_BUCKET || '').trim();
  if (!checkpointBucket) {
    throw new Error('CHECKPOINT_BUCKET environment variable is required');
  }

  const checkpointPrefix = env.CHECKPOINT_PREFIX || 'checkpoints/';
  const totalSteps = Number.parseInt(env.TOTAL_STEPS || '5', 10);
  const rawFailAtStep = (env.FAIL_AT_STEP || '').trim();
  const failAtStep = rawFailAtStep
    ? Number.parseInt(rawFailAtStep, 10)
    : undefined;
  const taskIndex = Number.parseInt(env.CLOUD_RUN_TASK_INDEX || '0', 10);
  const taskCount = Number.parseInt(env.CLOUD_RUN_TASK_COUNT || '1', 10);
  const taskAttempt = Number.parseInt(env.CLOUD_RUN_TASK_ATTEMPT || '0', 10);

  const controller = new AbortController();
  const onSigterm = () => {
    controller.abort();
  };
  process.on('SIGTERM', onSigterm);

  try {
    const storage = new Storage();
    await runTask(storage, {
      checkpointBucket,
      checkpointPrefix,
      taskIndex,
      taskCount,
      taskAttempt,
      totalSteps,
      failAtStep,
      signal: controller.signal,
    });
  } finally {
    process.off('SIGTERM', onSigterm);
  }
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(process.argv[1]).href
) {
  main().catch(err => {
    if (!err.code) {
      console.error(`error: ${err.message}`);
    }
    process.exitCode = 1;
  });
}
