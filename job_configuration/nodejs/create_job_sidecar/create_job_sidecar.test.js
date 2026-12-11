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
  createJobCalls: [],
  closed: false,
  nextCreateJob: null,
};

class FakeJobsClient {
  locationPath(projectId, locationId) {
    return `projects/${projectId}/locations/${locationId}`;
  }

  async createJob(request) {
    mockState.createJobCalls.push(request);
    return mockState.nextCreateJob(request);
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
      ALREADY_EXISTS: 6,
      DEADLINE_EXCEEDED: 4,
    },
  },
});

const {createJobSidecar} = await import('./create_job_sidecar.js');

test('createJobSidecar sends primary and sidecar containers and logs created job', async t => {
  mockState.createJobCalls = [];
  mockState.closed = false;
  const operation = {
    name: 'projects/example-project-id/locations/us-central1/operations/op-1',
    backoffSettings: {},
    async promise() {
      return [
        {
          name: 'projects/example-project-id/locations/us-central1/jobs/example-job',
          createTime: {seconds: '1700000000'},
          template: {
            template: {
              containers: [{name: 'app'}, {name: 'sidecar'}],
            },
          },
        },
      ];
    },
  };
  mockState.nextCreateJob = async () => [operation];

  const logs = [];
  t.mock.method(console, 'log', msg => logs.push(msg));

  await createJobSidecar('example-project-id', 'us-central1', 'example-job');

  assert.equal(mockState.closed, true);
  assert.equal(operation.backoffSettings.totalTimeoutMillis, 90000);
  assert.equal(mockState.createJobCalls.length, 1);
  const req = mockState.createJobCalls[0];
  assert.equal(req.parent, 'projects/example-project-id/locations/us-central1');
  assert.equal(req.jobId, 'example-job');
  const containers = req.job.template.template.containers;
  assert.equal(containers.length, 2);
  assert.equal(containers[0].name, 'app');
  assert.deepEqual(containers[0].dependsOn, ['sidecar']);
  assert.equal(containers[1].name, 'sidecar');
  assert.ok(logs.some(line => line.includes('Resource ID:')));
  assert.ok(logs.some(line => line.includes('Container Count: 2')));
  assert.ok(logs.some(line => line.includes('Containers: app, sidecar')));
});

test('createJobSidecar handles ALREADY_EXISTS error cleanly', async t => {
  mockState.createJobCalls = [];
  mockState.closed = false;
  mockState.nextCreateJob = async () => {
    throw Object.assign(new Error('already exists'), {code: 6});
  };

  const errors = [];
  t.mock.method(console, 'error', msg => errors.push(msg));

  await createJobSidecar('example-project-id', 'us-central1', 'example-job');

  assert.equal(mockState.closed, true);
  assert.equal(errors.length, 1);
  assert.match(errors[0], /^error: .*example-job/);
});

test('createJobSidecar handles DEADLINE_EXCEEDED without throwing', async t => {
  mockState.createJobCalls = [];
  mockState.closed = false;
  const operation = {
    name: 'projects/example-project-id/locations/us-central1/operations/op-2',
    backoffSettings: {},
    async promise() {
      throw Object.assign(new Error('timeout'), {code: 4});
    },
  };
  mockState.nextCreateJob = async () => [operation];

  const logs = [];
  t.mock.method(console, 'log', msg => logs.push(msg));

  await createJobSidecar('example-project-id', 'us-central1', 'example-job');

  assert.equal(mockState.closed, true);
  assert.ok(logs.some(line => line.includes('still running')));
});
