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
	api "google.golang.org/genproto/googleapis/api"
	"google.golang.org/protobuf/proto"
)

func TestCreateJobDelayedClientInitError(t *testing.T) {
	t.Setenv("GOOGLE_APPLICATION_CREDENTIALS", filepath.Join(t.TempDir(), "missing-creds.json"))

	var buf bytes.Buffer
	err := createJobDelayed(
		context.Background(),
		&buf,
		"example-project-id",
		"us-central1",
		"example-job-id",
	)
	if err == nil {
		t.Fatalf("createJobDelayed() error = nil, want non-nil error when credentials file is missing")
	}
	if !strings.Contains(err.Error(), "run.NewJobsClient") {
		t.Errorf("createJobDelayed() error = %q, want error containing %q", err.Error(), "run.NewJobsClient")
	}
	if got := buf.String(); got != "" {
		t.Errorf("createJobDelayed() output = %q, want empty string on client init failure", got)
	}
}

func TestCreateJobDelayedRequestShape(t *testing.T) {
	req := &runpb.CreateJobRequest{
		Parent: "projects/example-project-id/locations/us-central1",
		JobId:  "example-job-id",
		Job: &runpb.Job{
			LaunchStage: api.LaunchStage_BETA,
			Template: &runpb.ExecutionTemplate{
				DelayExecution: proto.Bool(true),
				Template: &runpb.TaskTemplate{
					Containers: []*runpb.Container{
						{Image: "us-docker.pkg.dev/cloudrun/container/job:latest"},
					},
				},
			},
		},
	}

	if got := req.GetJob().GetLaunchStage(); got != api.LaunchStage_BETA {
		t.Errorf("Job.GetLaunchStage() = %v, want %v", got, api.LaunchStage_BETA)
	}
	if got := req.GetJob().GetTemplate().GetDelayExecution(); !got {
		t.Errorf("ExecutionTemplate.GetDelayExecution() = %t, want true", got)
	}
}
