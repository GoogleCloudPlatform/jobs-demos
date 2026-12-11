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
	"context"
	"fmt"
	"log"
	"os"
	"strings"
)

func main() {
	ctx := context.Background()
	w := os.Stdout

	projectID := os.Getenv("GOOGLE_CLOUD_PROJECT")
	if projectID == "" && len(os.Args) > 1 {
		projectID = os.Args[1]
	}
	projectID = strings.Trim(projectID, "\"'")
	if projectID == "" {
		projectID = "example-project-id"
	}

	locationID := os.Getenv("LOCATION_ID")
	if locationID == "" && len(os.Args) > 2 {
		locationID = os.Args[2]
	}
	locationID = strings.Trim(locationID, "\"'")
	if locationID == "" {
		locationID = "us-central1"
	}

	jobID := os.Getenv("JOB_ID")
	if jobID == "" && len(os.Args) > 3 {
		jobID = os.Args[3]
	}
	jobID = strings.Trim(jobID, "\"'")
	if jobID == "" {
		jobID = "example-task-config-job"
	}

	serviceAccountEmail := os.Getenv("SERVICE_ACCOUNT_EMAIL")
	if serviceAccountEmail == "" && len(os.Args) > 4 {
		serviceAccountEmail = os.Args[4]
	}
	serviceAccountEmail = strings.Trim(serviceAccountEmail, "\"'")
	if serviceAccountEmail == "" {
		serviceAccountEmail = fmt.Sprintf("example-runner@%s.iam.gserviceaccount.com", projectID)
	}

	if err := createJobTaskConfig(ctx, w, projectID, locationID, jobID, serviceAccountEmail); err != nil {
		log.Fatalf("createJobTaskConfig failed: %v", err)
	}
}
