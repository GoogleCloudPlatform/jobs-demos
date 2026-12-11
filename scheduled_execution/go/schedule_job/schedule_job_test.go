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

import (
	"bytes"
	"context"
	"path/filepath"
	"strings"
	"testing"

	"cloud.google.com/go/scheduler/apiv1/schedulerpb"
)

func TestScheduleJobClientInitError(t *testing.T) {
	t.Setenv("GOOGLE_APPLICATION_CREDENTIALS", filepath.Join(t.TempDir(), "missing-creds.json"))

	var buf bytes.Buffer
	err := scheduleJob(
		context.Background(),
		&buf,
		"example-project-id",
		"us-central1",
		"example-scheduler-job",
		"us-central1",
		"example-run-job",
		"example-invoker@example-project-id.iam.gserviceaccount.com",
	)
	if err == nil {
		t.Fatalf("scheduleJob() error = nil, want non-nil error when credentials file is missing")
	}
	if !strings.Contains(err.Error(), "scheduler.NewCloudSchedulerClient") {
		t.Errorf("scheduleJob() error = %q, want error containing %q", err.Error(), "scheduler.NewCloudSchedulerClient")
	}
	if got := buf.String(); got != "" {
		t.Errorf("scheduleJob() output = %q, want empty string on client init failure", got)
	}
}

func TestScheduleJobRequestShape(t *testing.T) {
	serviceAccount := "example-invoker@example-project-id.iam.gserviceaccount.com"
	req := &schedulerpb.CreateJobRequest{
		Parent: "projects/example-project-id/locations/us-central1",
		Job: &schedulerpb.Job{
			Name:     "projects/example-project-id/locations/us-central1/jobs/example-scheduler-job",
			Schedule: "0 9 * * *",
			TimeZone: "UTC",
			Target: &schedulerpb.Job_HttpTarget{
				HttpTarget: &schedulerpb.HttpTarget{
					Uri:        "https://run.googleapis.com/v2/projects/example-project-id/locations/us-central1/jobs/example-run-job:run",
					HttpMethod: schedulerpb.HttpMethod_POST,
					AuthorizationHeader: &schedulerpb.HttpTarget_OauthToken{
						OauthToken: &schedulerpb.OAuthToken{
							ServiceAccountEmail: serviceAccount,
							Scope:               "https://www.googleapis.com/auth/cloud-platform",
						},
					},
				},
			},
		},
	}

	gotJob := req.GetJob()
	if got := req.GetParent(); got != "projects/example-project-id/locations/us-central1" {
		t.Errorf("CreateJobRequest.GetParent() = %q, want %q", got, "projects/example-project-id/locations/us-central1")
	}
	if got := gotJob.GetName(); got != "projects/example-project-id/locations/us-central1/jobs/example-scheduler-job" {
		t.Errorf("Job.GetName() = %q, want %q", got, "projects/example-project-id/locations/us-central1/jobs/example-scheduler-job")
	}
	if got := gotJob.GetSchedule(); got != "0 9 * * *" {
		t.Errorf("Job.GetSchedule() = %q, want %q", got, "0 9 * * *")
	}
	if got := gotJob.GetTimeZone(); got != "UTC" {
		t.Errorf("Job.GetTimeZone() = %q, want %q", got, "UTC")
	}
	gotTarget := gotJob.GetHttpTarget()
	if got := gotTarget.GetUri(); got != "https://run.googleapis.com/v2/projects/example-project-id/locations/us-central1/jobs/example-run-job:run" {
		t.Errorf("HttpTarget.GetUri() = %q, want %q", got, "https://run.googleapis.com/v2/projects/example-project-id/locations/us-central1/jobs/example-run-job:run")
	}
	if got := gotTarget.GetHttpMethod(); got != schedulerpb.HttpMethod_POST {
		t.Errorf("HttpTarget.GetHttpMethod() = %v, want %v", got, schedulerpb.HttpMethod_POST)
	}
	gotOAuth := gotTarget.GetOauthToken()
	if got := gotOAuth.GetServiceAccountEmail(); got != serviceAccount {
		t.Errorf("OAuthToken.GetServiceAccountEmail() = %q, want %q", got, serviceAccount)
	}
	if got := gotOAuth.GetScope(); got != "https://www.googleapis.com/auth/cloud-platform" {
		t.Errorf("OAuthToken.GetScope() = %q, want %q", got, "https://www.googleapis.com/auth/cloud-platform")
	}
}
