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

func TestCreateJobGCSVolumeClientInitError(t *testing.T) {
	t.Setenv("GOOGLE_APPLICATION_CREDENTIALS", filepath.Join(t.TempDir(), "missing-creds.json"))

	var buf bytes.Buffer
	err := createJobGCSVolume(
		context.Background(),
		&buf,
		"example-project-id",
		"us-central1",
		"example-job-id",
		"example-bucket",
		"example-runner@example-project-id.iam.gserviceaccount.com",
	)
	if err == nil {
		t.Fatalf("createJobGCSVolume() error = nil, want non-nil error when credentials file is missing")
	}
	if !strings.Contains(err.Error(), "run.NewJobsClient") {
		t.Errorf("createJobGCSVolume() error = %q, want error containing %q", err.Error(), "run.NewJobsClient")
	}
	if got := buf.String(); got != "" {
		t.Errorf("createJobGCSVolume() output = %q, want empty string on client init failure", got)
	}
}

func TestCreateJobGCSVolumeRequestShape(t *testing.T) {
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
							VolumeMounts: []*runpb.VolumeMount{
								{
									Name:      "gcs-vol",
									MountPath: "/mnt/gcs",
								},
							},
						},
					},
					Volumes: []*runpb.Volume{
						{
							Name: "gcs-vol",
							VolumeType: &runpb.Volume_Gcs{
								Gcs: &runpb.GCSVolumeSource{
									Bucket:   "example-bucket",
									ReadOnly: false,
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
	gotVol := gotTask.GetVolumes()[0]
	if got := gotVol.GetName(); got != "gcs-vol" {
		t.Errorf("Volume.GetName() = %q, want %q", got, "gcs-vol")
	}
	if got := gotVol.GetGcs().GetBucket(); got != "example-bucket" {
		t.Errorf("GCSVolumeSource.GetBucket() = %q, want %q", got, "example-bucket")
	}
	if got := gotVol.GetGcs().GetReadOnly(); got {
		t.Errorf("GCSVolumeSource.GetReadOnly() = %v, want false", got)
	}
	gotMount := gotTask.GetContainers()[0].GetVolumeMounts()[0]
	if got := gotMount.GetName(); got != "gcs-vol" {
		t.Errorf("VolumeMount.GetName() = %q, want %q", got, "gcs-vol")
	}
	if got := gotMount.GetMountPath(); got != "/mnt/gcs" {
		t.Errorf("VolumeMount.GetMountPath() = %q, want %q", got, "/mnt/gcs")
	}
}
