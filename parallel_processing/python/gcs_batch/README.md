# Parallel Processing Cloud Run Job (Python)

Processes lines of a private Cloud Storage text file in parallel across Cloud Run job tasks (`CLOUD_RUN_TASK_INDEX` / `CLOUD_RUN_TASK_COUNT`) and writes each task's SHA-256 summary to Cloud Storage.

## Environment variables

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `INPUT_BUCKET` | Yes | — | Private Cloud Storage bucket name. |
| `INPUT_FILE` | No | `input_file.txt` | Input object path in `INPUT_BUCKET`. |
| `OUTPUT_PREFIX` | No | `results/` | Output object prefix for `task-<index>.json`. |
| `STORAGE_API_ENDPOINT` | No | — | Optional custom Cloud Storage endpoint (for example, `https://storage.us-central1.rep.googleapis.com` or a Private Service Connect endpoint). |

## Deploy and run (Buildpacks)

```bash
PROJECT_ID=$(gcloud config get project)
REGION=us-central1
BUCKET_NAME="batch-input-${PROJECT_ID}-$(openssl rand -hex 2)"
SA_NAME="batch-job-runner"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

# Create a private bucket with uniform bucket-level access
gcloud storage buckets create "gs://${BUCKET_NAME}" \
  --location="${REGION}" \
  --uniform-bucket-level-access \
  --public-access-prevention

printf "record-01\nrecord-02\nrecord-03\nrecord-04\n" | \
  gcloud storage cp - "gs://${BUCKET_NAME}/input_file.txt"

# Create a dedicated least-privilege service account scoped to the bucket
gcloud iam service-accounts create "${SA_NAME}" \
  --display-name="Batch job runner"

gcloud storage buckets add-iam-policy-binding "gs://${BUCKET_NAME}" \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/storage.objectUser"

# Build with Buildpacks and deploy the Cloud Run job
gcloud run jobs deploy parallel-gcs-batch-py \
  --source=. \
  --region="${REGION}" \
  --service-account="${SA_EMAIL}" \
  --tasks=2 \
  --set-env-vars="INPUT_BUCKET=${BUCKET_NAME},INPUT_FILE=input_file.txt"

gcloud run jobs execute parallel-gcs-batch-py --region="${REGION}" --wait
```

## Cleanup

```bash
gcloud run jobs delete parallel-gcs-batch-py --region="${REGION}" --quiet
gcloud storage rm --recursive "gs://${BUCKET_NAME}"
gcloud iam service-accounts delete "${SA_EMAIL}" --quiet
```
