# Checkpointing Cloud Run Job (Python)

Persists per-step progress for each Cloud Run job task (`CLOUD_RUN_TASK_INDEX`) to a private Cloud Storage bucket, handles `SIGTERM` by flushing the latest checkpoint, and resumes from the saved checkpoint across retries (`CLOUD_RUN_TASK_ATTEMPT`).

## Environment variables

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `CHECKPOINT_BUCKET` | Yes | — | Private Cloud Storage bucket name for checkpoint objects. |
| `CHECKPOINT_PREFIX` | No | `checkpoints/` | Object prefix for `task-<index>.json` checkpoints. |
| `TOTAL_STEPS` | No | `5` | Total sequential steps to complete per task. |
| `FAIL_AT_STEP` | No | — | Optional step number (`1..TOTAL_STEPS`) that simulates a transient error on attempt `0` so retries resume from the prior checkpoint. |

## Deploy and run (Buildpacks)

```bash
PROJECT_ID=$(gcloud config get project)
REGION=us-central1
BUCKET_NAME="checkpoint-${PROJECT_ID}-$(openssl rand -hex 2)"
SA_NAME="checkpoint-job-runner"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

# Create a private bucket with uniform bucket-level access
gcloud storage buckets create "gs://${BUCKET_NAME}" \
  --location="${REGION}" \
  --uniform-bucket-level-access \
  --public-access-prevention

# Create a dedicated least-privilege service account scoped to the bucket
gcloud iam service-accounts create "${SA_NAME}" \
  --display-name="Checkpoint job runner"

gcloud storage buckets add-iam-policy-binding "gs://${BUCKET_NAME}" \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/storage.objectUser"

# Build with Buildpacks and deploy the Cloud Run job with retries enabled
gcloud run jobs deploy checkpoint-gcs-py \
  --source=. \
  --region="${REGION}" \
  --service-account="${SA_EMAIL}" \
  --tasks=2 \
  --max-retries=2 \
  --set-env-vars="CHECKPOINT_BUCKET=${BUCKET_NAME},TOTAL_STEPS=5,FAIL_AT_STEP=3"

gcloud run jobs execute checkpoint-gcs-py --region="${REGION}" --wait
```

## Cleanup

```bash
gcloud run jobs delete checkpoint-gcs-py --region="${REGION}" --quiet
gcloud storage rm --recursive "gs://${BUCKET_NAME}"
gcloud iam service-accounts delete "${SA_EMAIL}" --quiet
```
