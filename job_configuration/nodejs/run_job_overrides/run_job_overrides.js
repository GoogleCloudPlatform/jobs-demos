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

// [START cloudrun_v2_jobs_run_job_overrides]
import {v2} from '@google-cloud/run';
import {status} from '@grpc/grpc-js';

/**
 * Executes a Cloud Run job with per-execution task count, argument, and environment overrides.
 *
 * @param {string} projectId The Google Cloud project ID, for example "example-project-id".
 * @param {string} locationId The Cloud Run region, for example "us-central1".
 * @param {string} jobId The ID of the existing job, for example "example-job".
 */
async function runJobOverrides(projectId, locationId, jobId) {
  const containerOverride = {
    args: ['--mode=override'],
    env: [{name: 'EXECUTION_MODE', value: 'override'}],
  };
  const overrides = {
    containerOverrides: [containerOverride],
    taskCount: 2,
  };

  const client = new v2.JobsClient();
  try {
    let operation;
    try {
      // runJob starts a long-running execution. The execution is not complete
      // until the operation finishes.
      [operation] = await client.runJob({
        name: client.jobPath(projectId, locationId, jobId),
        overrides,
      });
    } catch (err) {
      if (err.code === status.NOT_FOUND) {
        console.error(
          `error: job '${jobId}' not found in location '${locationId}' for project '${projectId}'`,
        );
        return;
      }
      throw err;
    }
    console.log(
      `Started operation '${operation.name}'; waiting for completion.`,
    );

    try {
      // Poll for up to 90 seconds (90,000 ms); job executions may take longer
      // to complete.
      operation.backoffSettings.totalTimeoutMillis = 90000;
      const [execution] = await operation.promise();
      const createdAt = execution.createTime?.seconds
        ? new Date(Number(execution.createTime.seconds) * 1000).toISOString()
        : '';
      console.log(`Resource ID: ${execution.name}`);
      console.log(`Creation Date: ${createdAt}`);
      console.log(`Succeeded Count: ${execution.succeededCount}`);
      console.log(`Task Count: ${execution.taskCount}`);
      console.log(`Uid: ${execution.uid}`);
    } catch (err) {
      if (err.code === status.DEADLINE_EXCEEDED) {
        // Leaving the wait does not cancel the operation; it continues running
        // on the server.
        console.log(
          `Operation '${operation.name}' is still running; use this operation name to check progress later`,
        );
        return;
      }
      if (err.code === status.NOT_FOUND) {
        console.error(
          `error: job '${jobId}' not found in location '${locationId}' for project '${projectId}'`,
        );
        return;
      }
      console.error(
        `error: operation '${operation.name}' failed for job '${jobId}' in location '${locationId}' for project '${projectId}': ${err.message}`,
      );
    }
  } finally {
    await client.close();
  }
}
// [END cloudrun_v2_jobs_run_job_overrides]

export {runJobOverrides};
