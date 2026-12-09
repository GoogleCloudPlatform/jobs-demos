variable "project_id" {
  description = "Google Cloud Project ID"
  type        = string
}

variable "location_id" {
  description = "Google Cloud region for the Cloud Storage bucket and Cloud Run job"
  type        = string
  default     = "us-central1"
}

resource "random_id" "default" {
  byte_length = 2
}

resource "google_project_service" "storage" {
  project            = var.project_id
  service            = "storage.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "run" {
  project            = var.project_id
  service            = "run.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "artifactregistry" {
  project            = var.project_id
  service            = "artifactregistry.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "cloudbuild" {
  project            = var.project_id
  service            = "cloudbuild.googleapis.com"
  disable_on_destroy = false
}

resource "google_storage_bucket" "default" {
  name                        = "example-batch-${random_id.default.hex}-${var.project_id}"
  project                     = var.project_id
  location                    = var.location_id
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true

  depends_on = [google_project_service.storage]
}

resource "google_storage_bucket_object" "default" {
  name    = "input_file.txt"
  bucket  = google_storage_bucket.default.name
  content = <<-EOT
    record-01
    record-02
    record-03
    record-04
    record-05
    record-06
    record-07
    record-08
    record-09
    record-10
  EOT
}

resource "google_service_account" "default" {
  account_id   = "example-batch-job-${random_id.default.hex}"
  project      = var.project_id
  display_name = "Parallel processing Cloud Run job runner"
}

resource "google_storage_bucket_iam_member" "default" {
  bucket = google_storage_bucket.default.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.default.email}"
}

output "input_bucket" {
  description = "Private Cloud Storage bucket containing the input object and task outputs"
  value       = google_storage_bucket.default.name
}

output "input_file" {
  description = "Seeded input object name inside the Cloud Storage bucket"
  value       = google_storage_bucket_object.default.name
}

output "service_account_email" {
  description = "Least-privilege service account email for running the Cloud Run job"
  value       = google_service_account.default.email
}

output "location_id" {
  description = "Region where the Cloud Storage bucket was provisioned"
  value       = google_storage_bucket.default.location
}
