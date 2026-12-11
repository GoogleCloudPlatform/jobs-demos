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

class FakeCloudSchedulerClient {
  locationPath(projectId, locationId) {
    return `projects/${projectId}/locations/${locationId}`;
  }

  jobPath(projectId, locationId, jobId) {
    return `projects/${projectId}/locations/${locationId}/jobs/${jobId}`;
  }

  async createJob(request) {
    mockState.createJobCalls.push(request);
    return mockState.nextCreateJob(request);
  }

  async close() {
    mockState.closed = true;
  }
}

mock.module('@google-cloud/scheduler', {
  exports: {
    v1: {
      CloudSchedulerClient: FakeCloudSchedulerClient,
    },
  },
});

mock.module('@grpc/grpc-js', {
  exports: {
    status: {
      ALREADY_EXISTS: 6,
      PERMISSION_DENIED: 7,
    },
  },
});

const {scheduleJob} = await import('./schedule_job.js');

test('scheduleJob sends OAuth HTTP target and logs created job', async t => {
  mockState.createJobCalls = [];
  mockState.closed = false;
  mockState.nextCreateJob = async () => [
    {
      name: 'projects/example-project-id/locations/us-central1/jobs/example-scheduler-job',
      schedule: '0 9 * * *',
      state: 'ENABLED',
      timeZone: 'UTC',
    },
  ];

  const logs = [];
  t.mock.method(console, 'log', msg => logs.push(msg));

  await scheduleJob(
    'example-project-id',
    'us-central1',
    'example-scheduler-job',
    'us-central1',
    'example-run-job',
    'example-invoker@example-project-id.iam.gserviceaccount.com',
  );

  assert.equal(mockState.closed, true);
  assert.equal(mockState.createJobCalls.length, 1);
  const req = mockState.createJobCalls[0];
  assert.equal(req.parent, 'projects/example-project-id/locations/us-central1');
  assert.equal(
    req.job.name,
    'projects/example-project-id/locations/us-central1/jobs/example-scheduler-job',
  );
  assert.equal(req.job.schedule, '0 9 * * *');
  assert.equal(req.job.timeZone, 'UTC');
  assert.equal(
    req.job.httpTarget.uri,
    'https://run.googleapis.com/v2/projects/example-project-id/locations/us-central1/jobs/example-run-job:run',
  );
  assert.equal(req.job.httpTarget.httpMethod, 'POST');
  assert.equal(
    req.job.httpTarget.oauthToken.serviceAccountEmail,
    'example-invoker@example-project-id.iam.gserviceaccount.com',
  );
  assert.equal(
    req.job.httpTarget.oauthToken.scope,
    'https://www.googleapis.com/auth/cloud-platform',
  );
  assert.deepEqual(logs, [
    'Resource ID: projects/example-project-id/locations/us-central1/jobs/example-scheduler-job',
    'Schedule: 0 9 * * *',
    'State: ENABLED',
    'Time Zone: UTC',
  ]);
  assert.ok(!logs.some(line => line.includes('example-invoker@')));
});

test('scheduleJob handles ALREADY_EXISTS error cleanly', async t => {
  mockState.createJobCalls = [];
  mockState.closed = false;
  mockState.nextCreateJob = async () => {
    throw Object.assign(new Error('already exists'), {code: 6});
  };

  const errors = [];
  t.mock.method(console, 'error', msg => errors.push(msg));

  await scheduleJob(
    'example-project-id',
    'us-central1',
    'example-scheduler-job',
    'us-central1',
    'example-run-job',
    'example-invoker@example-project-id.iam.gserviceaccount.com',
  );

  assert.equal(mockState.closed, true);
  assert.equal(errors.length, 1);
  assert.match(errors[0], /^error: .*example-scheduler-job/);
});

test('scheduleJob propagates unexpected errors', async () => {
  mockState.createJobCalls = [];
  mockState.closed = false;
  mockState.nextCreateJob = async () => {
    throw Object.assign(new Error('permission denied'), {code: 7});
  };

  await assert.rejects(
    scheduleJob(
      'example-project-id',
      'us-central1',
      'example-scheduler-job',
      'us-central1',
      'example-run-job',
      'example-invoker@example-project-id.iam.gserviceaccount.com',
    ),
    {message: 'permission denied'},
  );
  assert.equal(mockState.closed, true);
});
