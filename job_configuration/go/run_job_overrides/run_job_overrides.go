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

// [START cloudrun_v2_jobs_run_job_overrides]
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

// runJobOverrides executes an existing Cloud Run job with per-execution overrides.
//
// projectID is the Google Cloud project ID, for example "example-project-id".
// locationID is the Cloud regional location ID, for example "us-central1".
// jobID is the identifier of the existing Cloud Run job, for example "example-job-id".
func runJobOverrides(ctx context.Context, w io.Writer, projectID, locationID, jobID string) error {
	client, err := run.NewJobsClient(ctx)
	if err != nil {
		return fmt.Errorf("run.NewJobsClient: %w", err)
	}
	defer client.Close()

	// Per-execution overrides apply only to this run and leave the job template unchanged.
	envOverride := &runpb.EnvVar{
		Name: "EXAMPLE_ENV",
		Values: &runpb.EnvVar_Value{
			Value: "example-override-value",
		},
	}
	containerOverride := &runpb.RunJobRequest_Overrides_ContainerOverride{
		Args: []string{"--example-flag=true"},
		Env:  []*runpb.EnvVar{envOverride},
	}
	overrides := &runpb.RunJobRequest_Overrides{
		TaskCount:          2,
		ContainerOverrides: []*runpb.RunJobRequest_Overrides_ContainerOverride{containerOverride},
	}
	req := &runpb.RunJobRequest{
		Name:      fmt.Sprintf("projects/%s/locations/%s/jobs/%s", projectID, locationID, jobID),
		Overrides: overrides,
	}

	// RunJob starts a long-running operation; the execution is not finished until the operation completes.
	op, err := client.RunJob(ctx, req)
	if status.Code(err) == codes.NotFound {
		fmt.Fprintf(w, "error: job %q not found in location %q for project %q\n", jobID, locationID, projectID)
		return nil
	}
	if err != nil {
		return fmt.Errorf("RunJob: %w", err)
	}
	fmt.Fprintf(w, "Started operation %q\n", op.Name())

	// Poll for up to 90 seconds; the operation may take longer to complete.
	waitCtx, cancel := context.WithTimeout(ctx, 90*time.Second)
	defer cancel()
	execution, err := op.Wait(waitCtx)
	if err != nil && errors.Is(waitCtx.Err(), context.DeadlineExceeded) {
		// Leaving the wait does not cancel the operation; it continues running on the server.
		fmt.Fprintf(w, "Operation %q is still running; use this operation name to check progress later\n", op.Name())
		return nil
	}
	if status.Code(err) == codes.NotFound {
		fmt.Fprintf(w, "error: operation %q failed: job %q not found in location %q for project %q\n", op.Name(), jobID, locationID, projectID)
		return nil
	}
	if err != nil {
		return fmt.Errorf("operation %q failed: %w", op.Name(), err)
	}

	fmt.Fprintf(w, "Resource ID: %s\n", execution.GetName())
	fmt.Fprintf(w, "Creation Date: %s\n", execution.GetCreateTime().AsTime().Format(time.RFC3339))
	fmt.Fprintf(w, "Succeeded Count: %d\n", execution.GetSucceededCount())
	fmt.Fprintf(w, "Task Count: %d\n", execution.GetTaskCount())
	fmt.Fprintf(w, "Uid: %s\n", execution.GetUid())
	return nil
}

// [END cloudrun_v2_jobs_run_job_overrides]
