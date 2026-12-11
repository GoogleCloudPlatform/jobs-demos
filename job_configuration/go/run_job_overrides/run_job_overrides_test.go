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
	"slices"
	"strings"
	"testing"

	"cloud.google.com/go/run/apiv2/runpb"
)

func TestRunJobOverridesClientInitError(t *testing.T) {
	t.Setenv("GOOGLE_APPLICATION_CREDENTIALS", filepath.Join(t.TempDir(), "missing-creds.json"))

	var buf bytes.Buffer
	err := runJobOverrides(
		context.Background(),
		&buf,
		"example-project-id",
		"us-central1",
		"example-job-id",
	)
	if err == nil {
		t.Fatalf("runJobOverrides() error = nil, want non-nil error when credentials file is missing")
	}
	if !strings.Contains(err.Error(), "run.NewJobsClient") {
		t.Errorf("runJobOverrides() error = %q, want error containing %q", err.Error(), "run.NewJobsClient")
	}
	if got := buf.String(); got != "" {
		t.Errorf("runJobOverrides() output = %q, want empty string on client init failure", got)
	}
}

func TestRunJobOverridesRequestShape(t *testing.T) {
	req := &runpb.RunJobRequest{
		Name: "projects/example-project-id/locations/us-central1/jobs/example-job-id",
		Overrides: &runpb.RunJobRequest_Overrides{
			TaskCount: 2,
			ContainerOverrides: []*runpb.RunJobRequest_Overrides_ContainerOverride{
				{
					Args: []string{"--example-flag=true"},
					Env: []*runpb.EnvVar{
						{
							Name: "EXAMPLE_ENV",
							Values: &runpb.EnvVar_Value{
								Value: "example-override-value",
							},
						},
					},
				},
			},
		},
	}

	gotOverrides := req.GetOverrides()
	if got := gotOverrides.GetTaskCount(); got != 2 {
		t.Errorf("RunJobRequest.Overrides.GetTaskCount() = %d, want 2", got)
	}
	if got := len(gotOverrides.GetContainerOverrides()); got != 1 {
		t.Fatalf("len(RunJobRequest.Overrides.GetContainerOverrides()) = %d, want 1", got)
	}
	gotContainer := gotOverrides.GetContainerOverrides()[0]
	wantArgs := []string{"--example-flag=true"}
	if got := gotContainer.GetArgs(); !slices.Equal(got, wantArgs) {
		t.Errorf("ContainerOverride.GetArgs() = %v, want %v", got, wantArgs)
	}
	if got := len(gotContainer.GetEnv()); got != 1 {
		t.Fatalf("len(ContainerOverride.GetEnv()) = %d, want 1", got)
	}
	if got := gotContainer.GetEnv()[0].GetName(); got != "EXAMPLE_ENV" {
		t.Errorf("EnvVar.GetName() = %q, want %q", got, "EXAMPLE_ENV")
	}
	if got := gotContainer.GetEnv()[0].GetValue(); got != "example-override-value" {
		t.Errorf("EnvVar.GetValue() = %q, want %q", got, "example-override-value")
	}
}
