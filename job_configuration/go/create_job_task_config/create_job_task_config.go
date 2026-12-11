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

// [START cloudrun_v2_jobs_create_job_task_config]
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
	"google.golang.org/protobuf/types/known/durationpb"
)

// createJobTaskConfig creates a Cloud Run job with task configuration and a custom service account.
//
// projectID is the Google Cloud project ID, for example "example-project-id".
// locationID is the Cloud regional location ID, for example "us-central1".
// jobID is the identifier for the new Cloud Run job, for example "example-job-id".
// serviceAccountEmail is the user-managed service account email attached to each task,
// for example "example-runner@example-project-id.iam.gserviceaccount.com".
func createJobTaskConfig(ctx context.Context, w io.Writer, projectID, locationID, jobID, serviceAccountEmail string) error {
	client, err := run.NewJobsClient(ctx)
	if err != nil {
		return fmt.Errorf("run.NewJobsClient: %w", err)
	}
	defer client.Close()

	// Assign a dedicated least-privilege service account and retry/timeout bounds.
	container := &runpb.Container{
		Image: "us-docker.pkg.dev/cloudrun/container/job:latest",
	}
	taskTemplate := &runpb.TaskTemplate{
		Containers: []*runpb.Container{container},
		Retries: &runpb.TaskTemplate_MaxRetries{
			MaxRetries: 3,
		},
		Timeout:        durationpb.New(600 * time.Second),
		ServiceAccount: serviceAccountEmail,
	}
	executionTemplate := &runpb.ExecutionTemplate{
		TaskCount:   2,
		Parallelism: 2,
		Template:    taskTemplate,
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

	fmt.Fprintf(w, "Resource ID: %s\n", createdJob.GetName())
	fmt.Fprintf(w, "Creation Date: %s\n", createdJob.GetCreateTime().AsTime().Format(time.RFC3339))
	fmt.Fprintf(w, "Max Retries: %d\n", createdJob.GetTemplate().GetTemplate().GetMaxRetries())
	fmt.Fprintf(w, "Parallelism: %d\n", createdJob.GetTemplate().GetParallelism())
	fmt.Fprintf(w, "Task Count: %d\n", createdJob.GetTemplate().GetTaskCount())
	fmt.Fprintf(w, "Timeout: %ds\n", createdJob.GetTemplate().GetTemplate().GetTimeout().GetSeconds())
	return nil
}

// [END cloudrun_v2_jobs_create_job_task_config]
