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

// [START cloudrun_v2_jobs_schedule_job]
import {v1} from '@google-cloud/scheduler';
import {status} from '@grpc/grpc-js';

/**
 * Creates a Cloud Scheduler job that triggers a Cloud Run job on a cron schedule.
 *
 * @param {string} projectId The Google Cloud project ID, for example "example-project-id".
 * @param {string} schedulerLocation The Cloud Scheduler region, for example "us-central1".
 * @param {string} schedulerJobId The ID for the new Cloud Scheduler job, for example "example-scheduler-job".
 * @param {string} cloudRunLocation The Cloud Run region, for example "us-central1".
 * @param {string} runJobId The ID of the target Cloud Run job, for example "example-run-job".
 * @param {string} serviceAccountEmail The invoker service account email with roles/run.invoker, for example "example-invoker@example-project-id.iam.gserviceaccount.com".
 * @param {string} [schedule='0 9 * * *'] The cron schedule expression.
 * @param {string} [timeZone='UTC'] The time zone name from the tz database.
 */
async function scheduleJob(
  projectId,
  schedulerLocation,
  schedulerJobId,
  cloudRunLocation,
  runJobId,
  serviceAccountEmail,
  schedule = '0 9 * * *',
  timeZone = 'UTC',
) {
  const client = new v1.CloudSchedulerClient();
  const parent = client.locationPath(projectId, schedulerLocation);
  const jobName = client.jobPath(projectId, schedulerLocation, schedulerJobId);
  const runUri = `https://run.googleapis.com/v2/projects/${projectId}/locations/${cloudRunLocation}/jobs/${runJobId}:run`;

  // Use OAuth token authentication because the target is a Google API (*.googleapis.com).
  const job = {
    name: jobName,
    schedule,
    timeZone,
    httpTarget: {
      uri: runUri,
      httpMethod: 'POST',
      oauthToken: {
        serviceAccountEmail,
        scope: 'https://www.googleapis.com/auth/cloud-platform',
      },
    },
  };

  try {
    const [response] = await client.createJob({
      parent,
      job,
    });
    console.log(`Resource ID: ${response.name}`);
    console.log(`Schedule: ${response.schedule}`);
    console.log(`State: ${response.state}`);
    console.log(`Time Zone: ${response.timeZone}`);
  } catch (err) {
    if (err.code === status.ALREADY_EXISTS) {
      console.error(
        `error: scheduler job '${schedulerJobId}' already exists in location '${schedulerLocation}' for project '${projectId}'`,
      );
      return;
    }
    throw err;
  } finally {
    await client.close();
  }
}
// [END cloudrun_v2_jobs_schedule_job]

export {scheduleJob};
