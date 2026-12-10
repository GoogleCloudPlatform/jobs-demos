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
import {createHash} from 'node:crypto';
import test from 'node:test';

import {
  buildStorageClient,
  computeShard,
  main,
  processLines,
  runTask,
} from './index.js';

test('computeShard partitions lines evenly and handles edge cases', () => {
  assert.deepEqual(computeShard(['a', 'b', 'c', 'd'], 0, 2), ['a', 'b']);
  assert.deepEqual(computeShard(['a', 'b', 'c'], 1, 2), ['c']);
  assert.deepEqual(computeShard([], 0, 2), []);
  assert.throws(() => computeShard(['a'], 0, 0), RangeError);
  assert.throws(() => computeShard(['a'], 2, 2), RangeError);
});

test('processLines computes SHA-256 digest', () => {
  const got = processLines(['record-01', 'record-02']);
  const wantDigest = createHash('sha256')
    .update('record-02', 'utf8')
    .digest('hex');
  assert.deepEqual(got, {count: 2, lastDigest: wantDigest});
});

test('runTask downloads input, shards, and uploads summary JSON', async () => {
  let savedName = '';
  let savedPayload = '';
  const fakeStorage = {
    bucket() {
      return {
        file(name) {
          if (name === 'input.txt') {
            return {
              async download() {
                return [Buffer.from('alpha\nbeta\ngamma\ndelta\n', 'utf8')];
              },
            };
          }
          savedName = name;
          return {
            async save(payload) {
              savedPayload = payload;
            },
          };
        },
      };
    },
  };

  await runTask(fakeStorage, {
    inputBucket: 'example-bucket',
    inputFile: 'input.txt',
    outputPrefix: 'results/',
    taskIndex: 1,
    taskCount: 2,
  });

  assert.equal(savedName, 'results/task-1.json');
  assert.deepEqual(JSON.parse(savedPayload), {
    task_index: 1,
    task_count: 2,
    lines_processed: 2,
    last_digest: createHash('sha256').update('delta', 'utf8').digest('hex'),
  });
});

test('runTask rethrows 404 errors for Cloud Run job retry', async () => {
  const notFound = Object.assign(new Error('No such object'), {code: 404});
  const fakeStorage = {
    bucket() {
      return {
        file() {
          return {
            async download() {
              throw notFound;
            },
          };
        },
      };
    },
  };

  await assert.rejects(
    () =>
      runTask(fakeStorage, {
        inputBucket: 'example-bucket',
        inputFile: 'missing.txt',
        outputPrefix: 'results/',
        taskIndex: 0,
        taskCount: 1,
      }),
    err => err.code === 404
  );
});

test('buildStorageClient configures custom endpoint', () => {
  const client = buildStorageClient(
    'https://storage.us-central1.rep.googleapis.com'
  );
  assert.equal(
    client.apiEndpoint,
    'https://storage.us-central1.rep.googleapis.com'
  );
});

test('main rejects when INPUT_BUCKET is missing', async () => {
  await assert.rejects(() => main({}), /INPUT_BUCKET/);
});
