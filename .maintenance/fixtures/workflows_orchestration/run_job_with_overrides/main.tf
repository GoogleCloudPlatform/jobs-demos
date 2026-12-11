variable "project_id" {
  description = "Google Cloud Project ID"
  type        = string
}

variable "location_id" {
  description = "Google Cloud region for the Cloud Run job and workflow"
  type        = string
  default     = "us-central1"
}

resource "random_id" "default" {
  byte_length = 2
}

resource "google_project_service" "run" {
  project            = var.project_id
  service            = "run.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "workflows" {
  project            = var.project_id
  service            = "workflows.googleapis.com"
  disable_on_destroy = false
}

resource "google_service_account" "default" {
  account_id   = "example-wf-run-job-${random_id.default.hex}"
  project      = var.project_id
  display_name = "Workflows Cloud Run job orchestrator"
}

resource "google_cloud_run_v2_job" "default" {
  name                = "example-wf-target-job-${random_id.default.hex}"
  location            = var.location_id
  project             = var.project_id
  deletion_protection = false

  template {
    template {
      containers {
        image = "us-docker.pkg.dev/cloudrun/container/job:latest"
      }
    }
  }

  depends_on = [google_project_service.run]
}

resource "google_cloud_run_v2_job_iam_member" "workflow_executor" {
  project  = var.project_id
  location = google_cloud_run_v2_job.default.location
  name     = google_cloud_run_v2_job.default.name
  role     = "roles/run.jobsExecutorWithOverrides"
  member   = "serviceAccount:${google_service_account.default.email}"
}

resource "google_project_iam_member" "workflow_run_viewer" {
  project = var.project_id
  role    = "roles/run.viewer"
  member  = "serviceAccount:${google_service_account.default.email}"
}

resource "google_project_iam_member" "workflow_logging" {
  project = var.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.default.email}"
}

resource "google_workflows_workflow" "default" {
  name                = "example-run-job-overrides-${random_id.default.hex}"
  region              = var.location_id
  project             = var.project_id
  description         = "Runs a Cloud Run v2 job with runtime overrides"
  service_account     = google_service_account.default.id
  deletion_protection = false
  source_contents     = file("${path.module}/../../../../workflows_orchestration/workflows/run_job_with_overrides/workflow.yaml")

  depends_on = [
    google_project_service.workflows,
    google_cloud_run_v2_job_iam_member.workflow_executor,
    google_project_iam_member.workflow_run_viewer,
    google_project_iam_member.workflow_logging,
  ]
}

output "workflow_name" {
  description = "Name of the deployed Cloud Workflow"
  value       = google_workflows_workflow.default.name
}

output "workflow_location" {
  description = "Region where the Cloud Workflow is deployed"
  value       = google_workflows_workflow.default.region
}

output "cloud_run_job_name" {
  description = "Name of the target Cloud Run v2 job"
  value       = google_cloud_run_v2_job.default.name
}

output "cloud_run_location" {
  description = "Region where the target Cloud Run v2 job is deployed"
  value       = google_cloud_run_v2_job.default.location
}
