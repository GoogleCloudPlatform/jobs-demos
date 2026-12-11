variable "project_id" {
  description = "Google Cloud Project ID"
  type        = string
}

variable "cloud_run_location" {
  description = "Google Cloud region for the target Cloud Run job"
  type        = string
  default     = "us-central1"
}

variable "scheduler_location" {
  description = "Google Cloud region for Cloud Scheduler jobs"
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

resource "google_project_service" "cloudscheduler" {
  project            = var.project_id
  service            = "cloudscheduler.googleapis.com"
  disable_on_destroy = false
}

resource "google_service_account" "invoker" {
  account_id   = "example-sched-inv-${random_id.default.hex}"
  project      = var.project_id
  display_name = "Cloud Scheduler invoker for Cloud Run job"
}

resource "google_cloud_run_v2_job" "default" {
  name                = "example-scheduled-job-${random_id.default.hex}"
  project             = var.project_id
  location            = var.cloud_run_location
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

resource "google_cloud_run_v2_job_iam_member" "invoker" {
  project  = google_cloud_run_v2_job.default.project
  location = google_cloud_run_v2_job.default.location
  name     = google_cloud_run_v2_job.default.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.invoker.email}"
}

output "cloud_run_job_id" {
  description = "Target Cloud Run v2 job ID invoked by Cloud Scheduler"
  value       = google_cloud_run_v2_job.default.name
}

output "cloud_run_location" {
  description = "Region where the target Cloud Run v2 job is deployed"
  value       = google_cloud_run_v2_job.default.location
}

output "scheduler_location" {
  description = "Region where Cloud Scheduler jobs are created"
  value       = var.scheduler_location
}

output "invoker_service_account_email" {
  description = "Least-privilege service account email with roles/run.invoker on the target Cloud Run job"
  value       = google_service_account.invoker.email
}
