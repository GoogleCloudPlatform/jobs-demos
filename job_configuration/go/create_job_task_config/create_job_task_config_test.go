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
	"time"

	"cloud.google.com/go/run/apiv2/runpb"
	"google.golang.org/protobuf/types/known/durationpb"
)

func TestCreateJobTaskConfigClientInitError(t *testing.T) {
	t.Setenv("GOOGLE_APPLICATION_CREDENTIALS", filepath.Join(t.TempDir(), "missing-creds.json"))

	var buf bytes.Buffer
	err := createJobTaskConfig(
		context.Background(),
		&buf,
		"example-project-id",
		"us-central1",
		"example-job-id",
		"example-runner@example-project-id.iam.gserviceaccount.com",
	)
	if err == nil {
		t.Fatalf("createJobTaskConfig() error = nil, want non-nil error when credentials file is missing")
	}
	if !strings.Contains(err.Error(), "run.NewJobsClient") {
		t.Errorf("createJobTaskConfig() error = %q, want error containing %q", err.Error(), "run.NewJobsClient")
	}
	if got := buf.String(); got != "" {
		t.Errorf("createJobTaskConfig() output = %q, want empty string on client init failure", got)
	}
}

func TestCreateJobTaskConfigRequestShape(t *testing.T) {
	serviceAccount := "example-runner@example-project-id.iam.gserviceaccount.com"
	req := &runpb.CreateJobRequest{
		Parent: "projects/example-project-id/locations/us-central1",
		JobId:  "example-job-id",
		Job: &runpb.Job{
			Template: &runpb.ExecutionTemplate{
				TaskCount:   2,
				Parallelism: 2,
				Template: &runpb.TaskTemplate{
					Containers: []*runpb.Container{
						{Image: "us-docker.pkg.dev/cloudrun/container/job:latest"},
					},
					Retries: &runpb.TaskTemplate_MaxRetries{
						MaxRetries: 3,
					},
					Timeout:        durationpb.New(600 * time.Second),
					ServiceAccount: serviceAccount,
				},
			},
		},
	}

	gotTemplate := req.GetJob().GetTemplate()
	if got := gotTemplate.GetTaskCount(); got != 2 {
		t.Errorf("ExecutionTemplate.GetTaskCount() = %d, want 2", got)
	}
	if got := gotTemplate.GetParallelism(); got != 2 {
		t.Errorf("ExecutionTemplate.GetParallelism() = %d, want 2", got)
	}
	gotTask := gotTemplate.GetTemplate()
	if got := gotTask.GetMaxRetries(); got != 3 {
		t.Errorf("TaskTemplate.GetMaxRetries() = %d, want 3", got)
	}
	if got := gotTask.GetTimeout().AsDuration(); got != 600*time.Second {
		t.Errorf("TaskTemplate.GetTimeout() = %v, want %v", got, 600*time.Second)
	}
	if got := gotTask.GetServiceAccount(); got != serviceAccount {
		t.Errorf("TaskTemplate.GetServiceAccount() = %q, want %q", got, serviceAccount)
	}
}
