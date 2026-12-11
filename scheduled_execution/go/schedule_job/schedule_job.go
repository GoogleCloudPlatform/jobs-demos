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

// [START cloudrun_v2_jobs_schedule_job]
import (
	"context"
	"fmt"
	"io"

	scheduler "cloud.google.com/go/scheduler/apiv1"
	"cloud.google.com/go/scheduler/apiv1/schedulerpb"
	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"
)

// scheduleJob creates a Cloud Scheduler HTTP job that invokes a Cloud Run job on a cron schedule.
//
// projectID is the Google Cloud project ID, for example "example-project-id".
// schedulerLocation is the Cloud Scheduler regional location ID, for example "us-central1".
// schedulerJobID is the identifier for the new Cloud Scheduler job, for example "example-scheduler-job".
// cloudRunLocation is the Cloud Run regional location ID, for example "us-central1".
// runJobID is the identifier of the target Cloud Run job, for example "example-run-job".
// serviceAccountEmail is the invoker service account email granted roles/run.invoker on the target job,
// for example "example-invoker@example-project-id.iam.gserviceaccount.com".
func scheduleJob(ctx context.Context, w io.Writer, projectID, schedulerLocation, schedulerJobID, cloudRunLocation, runJobID, serviceAccountEmail string) error {
	client, err := scheduler.NewCloudSchedulerClient(ctx)
	if err != nil {
		return fmt.Errorf("scheduler.NewCloudSchedulerClient: %w", err)
	}
	defer client.Close()

	parent := fmt.Sprintf("projects/%s/locations/%s", projectID, schedulerLocation)
	jobName := fmt.Sprintf("%s/jobs/%s", parent, schedulerJobID)
	runURI := fmt.Sprintf(
		"https://run.googleapis.com/v2/projects/%s/locations/%s/jobs/%s:run",
		projectID, cloudRunLocation, runJobID,
	)

	// Use OAuth token authentication because the target is a Google API (*.googleapis.com).
	oauthToken := &schedulerpb.OAuthToken{
		ServiceAccountEmail: serviceAccountEmail,
		Scope:               "https://www.googleapis.com/auth/cloud-platform",
	}
	httpTarget := &schedulerpb.HttpTarget{
		Uri:                 runURI,
		HttpMethod:          schedulerpb.HttpMethod_POST,
		AuthorizationHeader: &schedulerpb.HttpTarget_OauthToken{OauthToken: oauthToken},
	}
	job := &schedulerpb.Job{
		Name:     jobName,
		Schedule: "0 9 * * *",
		TimeZone: "UTC",
		Target:   &schedulerpb.Job_HttpTarget{HttpTarget: httpTarget},
	}
	req := &schedulerpb.CreateJobRequest{
		Parent: parent,
		Job:    job,
	}

	createdJob, err := client.CreateJob(ctx, req)
	if status.Code(err) == codes.AlreadyExists {
		fmt.Fprintf(w, "error: scheduler job %q already exists in location %q for project %q\n", schedulerJobID, schedulerLocation, projectID)
		return nil
	}
	if err != nil {
		return fmt.Errorf("CreateJob: %w", err)
	}

	fmt.Fprintf(w, "Resource ID: %s\n", createdJob.GetName())
	fmt.Fprintf(w, "Schedule: %s\n", createdJob.GetSchedule())
	fmt.Fprintf(w, "State: %s\n", createdJob.GetState().String())
	fmt.Fprintf(w, "Time Zone: %s\n", createdJob.GetTimeZone())
	return nil
}

// [END cloudrun_v2_jobs_schedule_job]
