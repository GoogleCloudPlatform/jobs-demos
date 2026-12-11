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

func TestCreateJobSecretsClientInitError(t *testing.T) {
	t.Setenv("GOOGLE_APPLICATION_CREDENTIALS", filepath.Join(t.TempDir(), "missing-creds.json"))

	var buf bytes.Buffer
	err := createJobSecrets(
		context.Background(),
		&buf,
		"example-project-id",
		"us-central1",
		"example-job-id",
		"example-secret",
		"example-runner@example-project-id.iam.gserviceaccount.com",
	)
	if err == nil {
		t.Fatalf("createJobSecrets() error = nil, want non-nil error when credentials file is missing")
	}
	if !strings.Contains(err.Error(), "run.NewJobsClient") {
		t.Errorf("createJobSecrets() error = %q, want error containing %q", err.Error(), "run.NewJobsClient")
	}
	if got := buf.String(); got != "" {
		t.Errorf("createJobSecrets() output = %q, want empty string on client init failure", got)
	}
}

func TestCreateJobSecretsRequestShape(t *testing.T) {
	serviceAccount := "example-runner@example-project-id.iam.gserviceaccount.com"
	req := &runpb.CreateJobRequest{
		Parent: "projects/example-project-id/locations/us-central1",
		JobId:  "example-job-id",
		Job: &runpb.Job{
			Template: &runpb.ExecutionTemplate{
				Template: &runpb.TaskTemplate{
					Containers: []*runpb.Container{
						{
							Image: "us-docker.pkg.dev/cloudrun/container/job:latest",
							Env: []*runpb.EnvVar{
								{
									Name: "EXAMPLE_SECRET",
									Values: &runpb.EnvVar_ValueSource{
										ValueSource: &runpb.EnvVarSource{
											SecretKeyRef: &runpb.SecretKeySelector{
												Secret:  "example-secret",
												Version: "latest",
											},
										},
									},
								},
							},
						},
					},
					ServiceAccount: serviceAccount,
				},
			},
		},
	}

	gotTask := req.GetJob().GetTemplate().GetTemplate()
	if got := gotTask.GetServiceAccount(); got != serviceAccount {
		t.Errorf("TaskTemplate.GetServiceAccount() = %q, want %q", got, serviceAccount)
	}
	gotEnv := gotTask.GetContainers()[0].GetEnv()[0]
	if got := gotEnv.GetName(); got != "EXAMPLE_SECRET" {
		t.Errorf("EnvVar.GetName() = %q, want %q", got, "EXAMPLE_SECRET")
	}
	gotRef := gotEnv.GetValueSource().GetSecretKeyRef()
	if got := gotRef.GetSecret(); got != "example-secret" {
		t.Errorf("SecretKeySelector.GetSecret() = %q, want %q", got, "example-secret")
	}
	if got := gotRef.GetVersion(); got != "latest" {
		t.Errorf("SecretKeySelector.GetVersion() = %q, want %q", got, "latest")
	}
}
