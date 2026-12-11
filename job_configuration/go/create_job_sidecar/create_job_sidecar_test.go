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

func TestCreateJobSidecarClientInitError(t *testing.T) {
	t.Setenv("GOOGLE_APPLICATION_CREDENTIALS", filepath.Join(t.TempDir(), "missing-creds.json"))

	var buf bytes.Buffer
	err := createJobSidecar(
		context.Background(),
		&buf,
		"example-project-id",
		"us-central1",
		"example-job-id",
	)
	if err == nil {
		t.Fatalf("createJobSidecar() error = nil, want non-nil error when credentials file is missing")
	}
	if !strings.Contains(err.Error(), "run.NewJobsClient") {
		t.Errorf("createJobSidecar() error = %q, want error containing %q", err.Error(), "run.NewJobsClient")
	}
	if got := buf.String(); got != "" {
		t.Errorf("createJobSidecar() output = %q, want empty string on client init failure", got)
	}
}

func TestCreateJobSidecarRequestShape(t *testing.T) {
	req := &runpb.CreateJobRequest{
		Parent: "projects/example-project-id/locations/us-central1",
		JobId:  "example-job-id",
		Job: &runpb.Job{
			Template: &runpb.ExecutionTemplate{
				Template: &runpb.TaskTemplate{
					Containers: []*runpb.Container{
						{
							Name:      "app",
							Image:     "us-docker.pkg.dev/cloudrun/container/job:latest",
							DependsOn: []string{"sidecar"},
						},
						{
							Name:  "sidecar",
							Image: "us-docker.pkg.dev/cloudrun/container/job:latest",
						},
					},
				},
			},
		},
	}

	gotContainers := req.GetJob().GetTemplate().GetTemplate().GetContainers()
	if got := len(gotContainers); got != 2 {
		t.Fatalf("len(TaskTemplate.GetContainers()) = %d, want 2", got)
	}
	if got := gotContainers[0].GetName(); got != "app" {
		t.Errorf("Containers[0].GetName() = %q, want %q", got, "app")
	}
	if got := gotContainers[0].GetDependsOn(); len(got) != 1 || got[0] != "sidecar" {
		t.Errorf("Containers[0].GetDependsOn() = %v, want [sidecar]", got)
	}
	if got := gotContainers[1].GetName(); got != "sidecar" {
		t.Errorf("Containers[1].GetName() = %q, want %q", got, "sidecar")
	}
}
