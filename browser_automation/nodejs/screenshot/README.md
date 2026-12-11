# Browser Automation Screenshot Cloud Run Job (Node.js)

Captures full-page website screenshots in parallel across Cloud Run job tasks (`CLOUD_RUN_TASK_INDEX` / `CLOUD_RUN_TASK_COUNT`) using headless Chromium via Puppeteer, and uploads PNG images to a private Cloud Storage bucket.

## Why a custom Dockerfile is used

Puppeteer requires headless Chromium and OS-level graphics and font libraries that Google Cloud Buildpacks do not bundle. This sample uses the official `ghcr.io/puppeteer/puppeteer:26.1.0` base image, which preinstalls a compatible Chromium binary and runs as the non-root `pptruser` user.

## Environment variables

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `OUTPUT_BUCKET` | Yes | — | Private Cloud Storage bucket name (must already exist). |
| `OUTPUT_PREFIX` | No | `screenshots/` | Object prefix for uploaded PNG screenshots. |
| `URLS` | No | — | Comma-separated target URLs used when no CLI URL arguments are provided. |
| `STORAGE_API_ENDPOINT` | No | — | Optional custom Cloud Storage endpoint (for example, `https://storage.us-central1.rep.googleapis.com` or a Private Service Connect endpoint). |
| `CLOUD_RUN_TASK_INDEX` | No | `0` | Zero-based task index set automatically by Cloud Run jobs. |
| `CLOUD_RUN_TASK_COUNT` | No | `1` | Total task count set automatically by Cloud Run jobs. |

## Deploy and run

```bash
PROJECT_ID=$(gcloud config get project)
REGION=us-central1
BUCKET_NAME="screenshot-output-${PROJECT_ID}-$(openssl rand -hex 2)"
SA_NAME="screenshot-job-runner"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud storage buckets create "gs://${BUCKET_NAME}" \
  --location="${REGION}" \
  --uniform-bucket-level-access \
  --public-access-prevention

gcloud iam service-accounts create "${SA_NAME}" \
  --display-name="Screenshot job runner"

gcloud storage buckets add-iam-policy-binding "gs://${BUCKET_NAME}" \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/storage.objectUser"

gcloud run jobs deploy browser-automation-screenshot \
  --source=. \
  --region="${REGION}" \
  --service-account="${SA_EMAIL}" \
  --tasks=2 \
  --memory=1Gi \
  --set-env-vars="OUTPUT_BUCKET=${BUCKET_NAME}" \
  --args="node,index.js,https://example.com,https://cloud.google.com"

gcloud run jobs execute browser-automation-screenshot --region="${REGION}" --wait
```

## Run unit tests locally

```bash
node --test
```

## Cleanup

```bash
gcloud run jobs delete browser-automation-screenshot --region="${REGION}" --quiet
gcloud storage rm --recursive "gs://${BUCKET_NAME}"
gcloud iam service-accounts delete "${SA_EMAIL}" --quiet
```
