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

// [START cloudrun_v2_jobs_create_job_gcs_volume]
import {v2} from '@google-cloud/run';
import {status} from '@grpc/grpc-js';

/**
 * Creates a Cloud Run job with a Cloud Storage FUSE volume mount.
 *
 * @param {string} projectId The Google Cloud project ID, for example "example-project-id".
 * @param {string} locationId The Cloud Run region, for example "us-central1".
 * @param {string} jobId The ID for the new job, for example "example-job".
 * @param {string} bucketName The Cloud Storage bucket name, for example "example-bucket".
 * @param {string} serviceAccountEmail The service account email for task execution, for example "example-sa@example-project-id.iam.gserviceaccount.com".
 */
async function createJobGcsVolume(
  projectId,
  locationId,
  jobId,
  bucketName,
  serviceAccountEmail,
) {
  const container = {
    image: 'us-docker.pkg.dev/cloudrun/container/job:latest',
    volumeMounts: [
      {
        name: 'gcs-vol',
        mountPath: '/mnt/gcs',
      },
    ],
  };
  const volume = {
    name: 'gcs-vol',
    gcs: {
      bucket: bucketName,
      readOnly: false,
    },
  };
  const taskTemplate = {
    containers: [container],
    volumes: [volume],
    serviceAccount: serviceAccountEmail,
  };
  const executionTemplate = {
    template: taskTemplate,
  };

  const client = new v2.JobsClient();
  try {
    let operation;
    try {
      // createJob starts a long-running operation. The job is not ready until
      // the operation completes.
      [operation] = await client.createJob({
        parent: client.locationPath(projectId, locationId),
        jobId,
        job: {template: executionTemplate},
      });
    } catch (err) {
      if (err.code === status.ALREADY_EXISTS) {
        console.error(
          `error: job '${jobId}' already exists in location '${locationId}' for project '${projectId}'`,
        );
        return;
      }
      throw err;
    }
    console.log(
      `Started operation '${operation.name}'; waiting for completion.`,
    );

    try {
      // Poll for up to 90 seconds (90,000 ms); job creation may take longer to
      // complete.
      operation.backoffSettings.totalTimeoutMillis = 90000;
      const [job] = await operation.promise();
      const createdAt = job.createTime?.seconds
        ? new Date(Number(job.createTime.seconds) * 1000).toISOString()
        : '';
      const volumeName = job.template?.template?.volumes?.[0]?.name ?? '';
      const mountPath =
        job.template?.template?.containers?.[0]?.volumeMounts?.[0]?.mountPath ??
        '';
      console.log(`Resource ID: ${job.name}`);
      console.log(`Creation Date: ${createdAt}`);
      console.log(`Mount Path: ${mountPath}`);
      console.log(`Volume Name: ${volumeName}`);
    } catch (err) {
      if (err.code === status.DEADLINE_EXCEEDED) {
        // Leaving the wait does not cancel the operation; it continues running
        // on the server.
        console.log(
          `Operation '${operation.name}' is still running; use this operation name to check progress later`,
        );
        return;
      }
      if (err.code === status.ALREADY_EXISTS) {
        console.error(
          `error: job '${jobId}' already exists in location '${locationId}' for project '${projectId}'`,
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
// [END cloudrun_v2_jobs_create_job_gcs_volume]

export {createJobGcsVolume};
