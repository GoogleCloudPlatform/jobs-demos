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

package main

// [START cloudrun_v2_jobs_create_job_gcs_volume]
import (
	"context"
	"errors"
	"fmt"
	"io"
	"time"

	run "cloud.google.com/go/run/apiv2"
	"cloud.google.com/go/run/apiv2/runpb"
	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"
)

// createJobGCSVolume creates a Cloud Run job that mounts a Cloud Storage bucket as a volume.
//
// projectID is the Google Cloud project ID, for example "example-project-id".
// locationID is the Cloud regional location ID, for example "us-central1".
// jobID is the identifier for the new Cloud Run job, for example "example-job-id".
// bucketName is the Cloud Storage bucket name to mount, for example "example-bucket".
// serviceAccountEmail is the user-managed service account email with access to the bucket,
// for example "example-runner@example-project-id.iam.gserviceaccount.com".
func createJobGCSVolume(ctx context.Context, w io.Writer, projectID, locationID, jobID, bucketName, serviceAccountEmail string) error {
	client, err := run.NewJobsClient(ctx)
	if err != nil {
		return fmt.Errorf("run.NewJobsClient: %w", err)
	}
	defer client.Close()

	// Mount the Cloud Storage bucket via Cloud Storage FUSE at /mnt/gcs.
	volume := &runpb.Volume{
		Name: "gcs-vol",
		VolumeType: &runpb.Volume_Gcs{
			Gcs: &runpb.GCSVolumeSource{
				Bucket:   bucketName,
				ReadOnly: false,
			},
		},
	}
	volumeMount := &runpb.VolumeMount{
		Name:      "gcs-vol",
		MountPath: "/mnt/gcs",
	}
	container := &runpb.Container{
		Image:        "us-docker.pkg.dev/cloudrun/container/job:latest",
		VolumeMounts: []*runpb.VolumeMount{volumeMount},
	}
	taskTemplate := &runpb.TaskTemplate{
		Containers:     []*runpb.Container{container},
		Volumes:        []*runpb.Volume{volume},
		ServiceAccount: serviceAccountEmail,
	}
	executionTemplate := &runpb.ExecutionTemplate{
		Template: taskTemplate,
	}
	req := &runpb.CreateJobRequest{
		Parent: fmt.Sprintf("projects/%s/locations/%s", projectID, locationID),
		JobId:  jobID,
		Job: &runpb.Job{
			Template: executionTemplate,
		},
	}

	// CreateJob starts a long-running operation; the job is not ready until the operation completes.
	op, err := client.CreateJob(ctx, req)
	if status.Code(err) == codes.AlreadyExists {
		fmt.Fprintf(w, "error: job %q already exists in location %q for project %q\n", jobID, locationID, projectID)
		return nil
	}
	if err != nil {
		return fmt.Errorf("CreateJob: %w", err)
	}
	fmt.Fprintf(w, "Started operation %q\n", op.Name())

	// Poll for up to 90 seconds; the operation may take longer to complete.
	waitCtx, cancel := context.WithTimeout(ctx, 90*time.Second)
	defer cancel()
	createdJob, err := op.Wait(waitCtx)
	if err != nil && errors.Is(waitCtx.Err(), context.DeadlineExceeded) {
		// Leaving the wait does not cancel the operation; it continues running on the server.
		fmt.Fprintf(w, "Operation %q is still running; use this operation name to check progress later\n", op.Name())
		return nil
	}
	if status.Code(err) == codes.AlreadyExists {
		fmt.Fprintf(w, "error: operation %q failed: job %q already exists in location %q for project %q\n", op.Name(), jobID, locationID, projectID)
		return nil
	}
	if err != nil {
		return fmt.Errorf("operation %q failed: %w", op.Name(), err)
	}

	var volumeName string
	if volumes := createdJob.GetTemplate().GetTemplate().GetVolumes(); len(volumes) > 0 {
		volumeName = volumes[0].GetName()
	}
	var mountPath string
	if containers := createdJob.GetTemplate().GetTemplate().GetContainers(); len(containers) > 0 {
		if mounts := containers[0].GetVolumeMounts(); len(mounts) > 0 {
			mountPath = mounts[0].GetMountPath()
		}
	}
	fmt.Fprintf(w, "Resource ID: %s\n", createdJob.GetName())
	fmt.Fprintf(w, "Creation Date: %s\n", createdJob.GetCreateTime().AsTime().Format(time.RFC3339))
	fmt.Fprintf(w, "Mount Path: %s\n", mountPath)
	fmt.Fprintf(w, "Volume Name: %s\n", volumeName)
	return nil
}

// [END cloudrun_v2_jobs_create_job_gcs_volume]
