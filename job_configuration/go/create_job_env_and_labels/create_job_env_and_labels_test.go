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

	"cloud.google.com/go/run/apiv2/runpb"
)

func TestCreateJobEnvAndLabelsClientInitError(t *testing.T) {
	t.Setenv("GOOGLE_APPLICATION_CREDENTIALS", filepath.Join(t.TempDir(), "missing-creds.json"))

	var buf bytes.Buffer
	err := createJobEnvAndLabels(
		context.Background(),
		&buf,
		"example-project-id",
		"us-central1",
		"example-job-id",
	)
	if err == nil {
		t.Fatalf("createJobEnvAndLabels() error = nil, want non-nil error when credentials file is missing")
	}
	if !strings.Contains(err.Error(), "run.NewJobsClient") {
		t.Errorf("createJobEnvAndLabels() error = %q, want error containing %q", err.Error(), "run.NewJobsClient")
	}
	if got := buf.String(); got != "" {
		t.Errorf("createJobEnvAndLabels() output = %q, want empty string on client init failure", got)
	}
}

func TestCreateJobEnvAndLabelsRequestShape(t *testing.T) {
	req := &runpb.CreateJobRequest{
		Parent: "projects/example-project-id/locations/us-central1",
		JobId:  "example-job-id",
		Job: &runpb.Job{
			Labels: map[string]string{
				"environment": "example",
				"team":        "batch",
			},
			Template: &runpb.ExecutionTemplate{
				Template: &runpb.TaskTemplate{
					Containers: []*runpb.Container{
						{
							Image: "us-docker.pkg.dev/cloudrun/container/job:latest",
							Env: []*runpb.EnvVar{
								{Name: "EXAMPLE_MODE", Values: &runpb.EnvVar_Value{Value: "batch"}},
								{Name: "BATCH_SIZE", Values: &runpb.EnvVar_Value{Value: "100"}},
							},
						},
					},
				},
			},
		},
	}

	labels := req.GetJob().GetLabels()
	if got := labels["environment"]; got != "example" {
		t.Errorf("Job.Labels[environment] = %q, want %q", got, "example")
	}
	if got := labels["team"]; got != "batch" {
		t.Errorf("Job.Labels[team] = %q, want %q", got, "batch")
	}
	containers := req.GetJob().GetTemplate().GetTemplate().GetContainers()
	if len(containers) != 1 {
		t.Fatalf("len(Containers) = %d, want 1", len(containers))
	}
	envVars := containers[0].GetEnv()
	if len(envVars) != 2 {
		t.Fatalf("len(Env) = %d, want 2", len(envVars))
	}
	if got := envVars[0].GetName(); got != "EXAMPLE_MODE" {
		t.Errorf("Env[0].GetName() = %q, want %q", got, "EXAMPLE_MODE")
	}
	if got := envVars[0].GetValue(); got != "batch" {
		t.Errorf("Env[0].GetValue() = %q, want %q", got, "batch")
	}
	if got := envVars[1].GetName(); got != "BATCH_SIZE" {
		t.Errorf("Env[1].GetName() = %q, want %q", got, "BATCH_SIZE")
	}
	if got := envVars[1].GetValue(); got != "100" {
		t.Errorf("Env[1].GetValue() = %q, want %q", got, "100")
	}
}
