variable "project_id" {
  description = "Google Cloud Project ID"
  type        = string
}

variable "location_id" {
  description = "Google Cloud region with NVIDIA L4 GPU support for Cloud Run jobs"
  type        = string
  default     = "us-central1"
}

variable "container_image" {
  description = "Container image URI for the GPU batch inference Cloud Run job"
  type        = string
  default     = "us-docker.pkg.dev/cloudrun/container/job:latest"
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

resource "google_storage_bucket" "default" {
  name                        = "example-gpu-inference-${random_id.default.hex}-${var.project_id}"
  project                     = var.project_id
  location                    = var.location_id
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true

  depends_on = [google_project_service.storage]
}

resource "google_storage_bucket_object" "sample_input" {
  name         = "prompts/input.jsonl"
  bucket       = google_storage_bucket.default.name
  content_type = "application/x-ndjson"
  content      = <<-EOT
    {"id": "prompt-1", "prompt": "Summarize the Cloud Run GPU pricing model."}
    {"id": "prompt-2", "prompt": "How does Cloud Run jobs shard tasks?"}
    {"id": "prompt-3", "prompt": "Explain SIGTERM handling in batch workers."}
    {"id": "prompt-4", "prompt": "List best practices for private GCS buckets."}
  EOT
}

resource "google_service_account" "default" {
  account_id   = "example-gpu-job-${random_id.default.hex}"
  project      = var.project_id
  display_name = "GPU batch inference Cloud Run job runner"
}

resource "google_storage_bucket_iam_member" "default" {
  bucket = google_storage_bucket.default.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.default.email}"
}

resource "google_cloud_run_v2_job" "default" {
  name                = "example-gpu-batch-inference-${random_id.default.hex}"
  project             = var.project_id
  location            = var.location_id
  deletion_protection = false

  template {
    task_count = 2

    template {
      service_account               = google_service_account.default.email
      gpu_zonal_redundancy_disabled = true

      node_selector {
        accelerator = "nvidia-l4"
      }

      containers {
        image = var.container_image

        resources {
          limits = {
            cpu              = "4"
            memory           = "16Gi"
            "nvidia.com/gpu" = "1"
          }
        }

        env {
          name  = "INPUT_BUCKET"
          value = google_storage_bucket.default.name
        }

        env {
          name  = "INPUT_OBJECT"
          value = google_storage_bucket_object.sample_input.name
        }

        env {
          name  = "OUTPUT_BUCKET"
          value = google_storage_bucket.default.name
        }

        env {
          name  = "OUTPUT_PREFIX"
          value = "results/"
        }
      }
    }
  }

  depends_on = [
    google_project_service.run,
    google_storage_bucket_iam_member.default,
  ]
}

output "input_bucket" {
  description = "Private Cloud Storage bucket containing the sample JSONL prompts"
  value       = google_storage_bucket.default.name
}

output "input_object" {
  description = "Object name of the sample input JSONL file"
  value       = google_storage_bucket_object.sample_input.name
}

output "output_bucket" {
  description = "Private Cloud Storage bucket for per-task JSONL inference output"
  value       = google_storage_bucket.default.name
}

output "service_account_email" {
  description = "Least-privilege service account email for running the GPU Cloud Run job"
  value       = google_service_account.default.email
}

output "cloud_run_job_name" {
  description = "Provisioned Cloud Run v2 job configured with NVIDIA L4 GPUs"
  value       = google_cloud_run_v2_job.default.name
}

output "location_id" {
  description = "Region where the GPU Cloud Run job and Cloud Storage bucket were provisioned"
  value       = google_storage_bucket.default.location
}
