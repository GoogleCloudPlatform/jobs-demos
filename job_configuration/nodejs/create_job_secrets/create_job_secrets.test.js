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

const {createJobSecrets} = await import('./create_job_secrets.js');

test('createJobSecrets sends secret env var config and logs non-sensitive job info', async t => {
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
            taskCount: 1,
            template: {
              containers: [
                {
                  env: [
                    {
                      name: 'EXAMPLE_SECRET',
                      valueSource: {
                        secretKeyRef: {
                          secret: 'example-secret',
                          version: 'latest',
                        },
                      },
                    },
                  ],
                },
              ],
            },
          },
        },
      ];
    },
  };
  mockState.nextCreateJob = async () => [operation];

  const logs = [];
  t.mock.method(console, 'log', msg => logs.push(msg));

  await createJobSecrets(
    'example-project-id',
    'us-central1',
    'example-job',
    'example-secret',
    'example-sa@example-project-id.iam.gserviceaccount.com',
  );

  assert.equal(mockState.closed, true);
  assert.equal(operation.backoffSettings.totalTimeoutMillis, 90000);
  assert.equal(mockState.createJobCalls.length, 1);
  const req = mockState.createJobCalls[0];
  assert.equal(req.parent, 'projects/example-project-id/locations/us-central1');
  assert.equal(req.jobId, 'example-job');
  assert.equal(
    req.job.template.template.serviceAccount,
    'example-sa@example-project-id.iam.gserviceaccount.com',
  );
  assert.deepEqual(req.job.template.template.containers[0].env[0], {
    name: 'EXAMPLE_SECRET',
    valueSource: {
      secretKeyRef: {
        secret: 'example-secret',
        version: 'latest',
      },
    },
  });
  assert.ok(logs.some(line => line.includes('Resource ID:')));
  assert.ok(logs.some(line => line.includes('Secret Name: example-secret')));
  assert.ok(logs.some(line => line.includes('Task Count: 1')));
  assert.ok(!logs.some(line => line.includes('example-sa@')));
});

test('createJobSecrets handles ALREADY_EXISTS error cleanly', async t => {
  mockState.createJobCalls = [];
  mockState.closed = false;
  mockState.nextCreateJob = async () => {
    throw Object.assign(new Error('already exists'), {code: 6});
  };

  const errors = [];
  t.mock.method(console, 'error', msg => errors.push(msg));

  await createJobSecrets(
    'example-project-id',
    'us-central1',
    'example-job',
    'example-secret',
    'example-sa@example-project-id.iam.gserviceaccount.com',
  );

  assert.equal(mockState.closed, true);
  assert.equal(errors.length, 1);
  assert.match(errors[0], /^error: .*example-job/);
});

test('createJobSecrets handles DEADLINE_EXCEEDED without throwing', async t => {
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

  await createJobSecrets(
    'example-project-id',
    'us-central1',
    'example-job',
    'example-secret',
    'example-sa@example-project-id.iam.gserviceaccount.com',
  );

  assert.equal(mockState.closed, true);
  assert.ok(logs.some(line => line.includes('still running')));
});
