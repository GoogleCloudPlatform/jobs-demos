// Copyright 2026 Google LLC
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

import assert from 'node:assert/strict';
import test, {mock} from 'node:test';

const mockState = {
  runJobCalls: [],
  closed: false,
  nextRunJob: null,
};

class FakeJobsClient {
  jobPath(projectId, locationId, jobId) {
    return `projects/${projectId}/locations/${locationId}/jobs/${jobId}`;
  }

  async runJob(request) {
    mockState.runJobCalls.push(request);
    return mockState.nextRunJob(request);
  }

  async close() {
    mockState.closed = true;
  }
}

mock.module('@google-cloud/run', {
  exports: {
    v2: {
      JobsClient: FakeJobsClient,
    },
  },
});

mock.module('@grpc/grpc-js', {
  exports: {
    status: {
      NOT_FOUND: 5,
      DEADLINE_EXCEEDED: 4,
    },
  },
});

const {runJobOverrides} = await import('./run_job_overrides.js');

test('runJobOverrides sends overrides and logs execution', async t => {
  mockState.runJobCalls = [];
  mockState.closed = false;
  const operation = {
    name: 'projects/example-project-id/locations/us-central1/operations/op-1',
    backoffSettings: {},
    async promise() {
      return [
        {
          name: 'projects/example-project-id/locations/us-central1/jobs/example-job/executions/exec-1',
          uid: 'exec-uid-123',
          createTime: {seconds: '1700000000'},
          taskCount: 2,
          succeededCount: 2,
        },
      ];
    },
  };
  mockState.nextRunJob = async () => [operation];

  const logs = [];
  t.mock.method(console, 'log', msg => logs.push(msg));

  await runJobOverrides('example-project-id', 'us-central1', 'example-job');

  assert.equal(mockState.closed, true);
  assert.equal(operation.backoffSettings.totalTimeoutMillis, 90000);
  assert.equal(mockState.runJobCalls.length, 1);
  const req = mockState.runJobCalls[0];
  assert.equal(
    req.name,
    'projects/example-project-id/locations/us-central1/jobs/example-job',
  );
  assert.equal(req.overrides.taskCount, 2);
  assert.deepEqual(req.overrides.containerOverrides, [
    {
      args: ['--mode=override'],
      env: [{name: 'EXECUTION_MODE', value: 'override'}],
    },
  ]);
  assert.ok(logs.some(line => line.includes('Resource ID:')));
  assert.ok(logs.some(line => line.includes('Task Count: 2')));
});

test('runJobOverrides handles NOT_FOUND error cleanly', async t => {
  mockState.runJobCalls = [];
  mockState.closed = false;
  mockState.nextRunJob = async () => {
    throw Object.assign(new Error('not found'), {code: 5});
  };

  const errors = [];
  t.mock.method(console, 'error', msg => errors.push(msg));

  await runJobOverrides('example-project-id', 'us-central1', 'example-job');

  assert.equal(mockState.closed, true);
  assert.equal(errors.length, 1);
  assert.match(errors[0], /^error: .*example-job/);
});

test('runJobOverrides handles DEADLINE_EXCEEDED without throwing', async t => {
  mockState.runJobCalls = [];
  mockState.closed = false;
  const operation = {
    name: 'projects/example-project-id/locations/us-central1/operations/op-2',
    backoffSettings: {},
    async promise() {
      throw Object.assign(new Error('timeout'), {code: 4});
    },
  };
  mockState.nextRunJob = async () => [operation];

  const logs = [];
  t.mock.method(console, 'log', msg => logs.push(msg));

  await runJobOverrides('example-project-id', 'us-central1', 'example-job');

  assert.equal(mockState.closed, true);
  assert.ok(logs.some(line => line.includes('still running')));
});
