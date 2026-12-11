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

import assert from 'node:assert/strict';
import test from 'node:test';

import {main, runTask, validateTaskConfig} from './index.js';

function createFakeStorage(store) {
  return {
    bucket() {
      return {
        file(name) {
          return {
            async download() {
              if (!store.has(name)) {
                throw Object.assign(new Error(`No such object: ${name}`), {
                  code: 404,
                });
              }
              return [Buffer.from(store.get(name), 'utf8')];
            },
            async save(payload) {
              store.set(name, payload);
            },
          };
        },
      };
    },
  };
}

test('validateTaskConfig rejects invalid task bounds and step settings', () => {
  assert.throws(
    () =>
      validateTaskConfig({
        checkpointBucket: '',
        taskIndex: 0,
        taskCount: 1,
        taskAttempt: 0,
        totalSteps: 5,
      }),
    /CHECKPOINT_BUCKET/
  );
  assert.throws(
    () =>
      validateTaskConfig({
        checkpointBucket: 'example-bucket',
        taskIndex: 0,
        taskCount: 0,
        taskAttempt: 0,
        totalSteps: 5,
      }),
    RangeError
  );
  assert.throws(
    () =>
      validateTaskConfig({
        checkpointBucket: 'example-bucket',
        taskIndex: 2,
        taskCount: 2,
        taskAttempt: 0,
        totalSteps: 5,
      }),
    RangeError
  );
  assert.throws(
    () =>
      validateTaskConfig({
        checkpointBucket: 'example-bucket',
        taskIndex: 0,
        taskCount: 1,
        taskAttempt: -1,
        totalSteps: 5,
      }),
    RangeError
  );
  assert.throws(
    () =>
      validateTaskConfig({
        checkpointBucket: 'example-bucket',
        taskIndex: 0,
        taskCount: 1,
        taskAttempt: 0,
        totalSteps: 5,
        failAtStep: 6,
      }),
    RangeError
  );
});

test('runTask fails at FAIL_AT_STEP on attempt 0 and resumes on retry', async () => {
  const store = new Map();
  const fakeStorage = createFakeStorage(store);

  await assert.rejects(
    () =>
      runTask(fakeStorage, {
        checkpointBucket: 'example-bucket',
        checkpointPrefix: 'checkpoints/',
        taskIndex: 1,
        taskCount: 2,
        taskAttempt: 0,
        totalSteps: 5,
        failAtStep: 3,
      }),
    /Simulated transient failure at step 3/
  );

  assert.deepEqual(JSON.parse(store.get('checkpoints/task-1.json')), {
    task_index: 1,
    task_attempt: 0,
    completed_step: 2,
    total_steps: 5,
    status: 'in_progress',
  });

  const resumed = await runTask(fakeStorage, {
    checkpointBucket: 'example-bucket',
    checkpointPrefix: 'checkpoints/',
    taskIndex: 1,
    taskCount: 2,
    taskAttempt: 1,
    totalSteps: 5,
    failAtStep: 3,
  });

  assert.deepEqual(resumed, {
    task_index: 1,
    task_attempt: 1,
    completed_step: 5,
    total_steps: 5,
    status: 'completed',
  });
  assert.deepEqual(JSON.parse(store.get('checkpoints/task-1.json')), resumed);
});

test('runTask flushes checkpoint and throws on SIGTERM abort signal', async () => {
  const store = new Map([
    [
      'checkpoints/task-0.json',
      JSON.stringify({
        task_index: 0,
        task_attempt: 0,
        completed_step: 2,
        total_steps: 5,
        status: 'in_progress',
      }),
    ],
  ]);
  const fakeStorage = createFakeStorage(store);
  const controller = new AbortController();
  controller.abort();

  await assert.rejects(
    () =>
      runTask(fakeStorage, {
        checkpointBucket: 'example-bucket',
        checkpointPrefix: 'checkpoints/',
        taskIndex: 0,
        taskCount: 1,
        taskAttempt: 0,
        totalSteps: 5,
        signal: controller.signal,
      }),
    /SIGTERM/
  );

  assert.deepEqual(JSON.parse(store.get('checkpoints/task-0.json')), {
    task_index: 0,
    task_attempt: 0,
    completed_step: 2,
    total_steps: 5,
    status: 'interrupted',
  });
});

test('runTask rethrows non-404 storage errors', async () => {
  const forbidden = Object.assign(new Error('Permission denied'), {code: 403});
  const fakeStorage = {
    bucket() {
      return {
        file() {
          return {
            async download() {
              throw forbidden;
            },
          };
        },
      };
    },
  };

  await assert.rejects(
    () =>
      runTask(fakeStorage, {
        checkpointBucket: 'example-bucket',
        checkpointPrefix: 'checkpoints/',
        taskIndex: 0,
        taskCount: 1,
        taskAttempt: 0,
        totalSteps: 3,
      }),
    err => err.code === 403
  );
});

test('main rejects when CHECKPOINT_BUCKET is missing', async () => {
  await assert.rejects(() => main({}), /CHECKPOINT_BUCKET/);
});
