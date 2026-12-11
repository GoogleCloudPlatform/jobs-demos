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

// [START cloudrun_v2_jobs_create_job_sidecar]
import (
	"context"
	"errors"
	"fmt"
	"io"
	"strings"
	"time"

	run "cloud.google.com/go/run/apiv2"
	"cloud.google.com/go/run/apiv2/runpb"
	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"
)

// createJobSidecar creates a Cloud Run job with a primary container and a sidecar container.
//
// projectID is the Google Cloud project ID, for example "example-project-id".
// locationID is the Cloud regional location ID, for example "us-central1".
// jobID is the identifier for the new Cloud Run job, for example "example-job-id".
func createJobSidecar(ctx context.Context, w io.Writer, projectID, locationID, jobID string) error {
	client, err := run.NewJobsClient(ctx)
	if err != nil {
		return fmt.Errorf("run.NewJobsClient: %w", err)
	}
	defer client.Close()

	// Start the sidecar container before the primary application container.
	primaryContainer := &runpb.Container{
		Name:      "app",
		Image:     "us-docker.pkg.dev/cloudrun/container/job:latest",
		DependsOn: []string{"sidecar"},
	}
	sidecarProbe := &runpb.Probe{
		ProbeType: &runpb.Probe_TcpSocket{
			TcpSocket: &runpb.TCPSocketAction{Port: 8080},
		},
	}
	sidecarContainer := &runpb.Container{
		Name:         "sidecar",
		Image:        "us-docker.pkg.dev/cloudrun/container/job:latest",
		StartupProbe: sidecarProbe,
	}
	taskTemplate := &runpb.TaskTemplate{
		Containers: []*runpb.Container{primaryContainer, sidecarContainer},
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

	containers := createdJob.GetTemplate().GetTemplate().GetContainers()
	containerNames := make([]string, 0, len(containers))
	for _, c := range containers {
		containerNames = append(containerNames, c.GetName())
	}
	fmt.Fprintf(w, "Resource ID: %s\n", createdJob.GetName())
	fmt.Fprintf(w, "Creation Date: %s\n", createdJob.GetCreateTime().AsTime().Format(time.RFC3339))
	fmt.Fprintf(w, "Container Count: %d\n", len(containers))
	fmt.Fprintf(w, "Containers: %s\n", strings.Join(containerNames, ", "))
	return nil
}

// [END cloudrun_v2_jobs_create_job_sidecar]
