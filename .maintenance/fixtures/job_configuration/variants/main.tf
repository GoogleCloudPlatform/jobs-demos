variable "project_id" {
  description = "Google Cloud Project ID"
  type        = string
}

variable "location_id" {
  description = "Google Cloud region for the Cloud Storage bucket and Cloud Run jobs"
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

resource "google_project_service" "secretmanager" {
  project            = var.project_id
  service            = "secretmanager.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "storage" {
  project            = var.project_id
  service            = "storage.googleapis.com"
  disable_on_destroy = false
}

resource "google_service_account" "default" {
  account_id   = "example-run-job-${random_id.default.hex}"
  project      = var.project_id
  display_name = "Cloud Run job configuration sample runner"
}

resource "google_storage_bucket" "default" {
  name                        = "example-run-job-${random_id.default.hex}-${var.project_id}"
  project                     = var.project_id
  location                    = var.location_id
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true

  depends_on = [google_project_service.storage]
}

resource "google_storage_bucket_iam_member" "default" {
  bucket = google_storage_bucket.default.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.default.email}"
}

resource "google_secret_manager_secret" "default" {
  secret_id = "example-run-job-secret-${random_id.default.hex}"
  project   = var.project_id

  replication {
    auto {}
  }

  depends_on = [google_project_service.secretmanager]
}

resource "google_secret_manager_secret_version" "default" {
  secret      = google_secret_manager_secret.default.id
  secret_data = "example-secret-value"
}

resource "google_secret_manager_secret_iam_member" "default" {
  project   = var.project_id
  secret_id = google_secret_manager_secret.default.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.default.email}"
}

output "service_account_email" {
  description = "Least-privilege service account email attached to Cloud Run job tasks"
  value       = google_service_account.default.email
}

output "bucket_name" {
  description = "Private uniform-access Cloud Storage bucket for volume mount samples"
  value       = google_storage_bucket.default.name
}

output "secret_id" {
  description = "Secret Manager secret identifier for secret environment variable samples"
  value       = google_secret_manager_secret.default.secret_id
}

output "location_id" {
  description = "Region where the Cloud Storage bucket and Cloud Run jobs are provisioned"
  value       = google_storage_bucket.default.location
}
