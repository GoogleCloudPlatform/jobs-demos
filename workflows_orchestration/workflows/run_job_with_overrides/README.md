# Run a Cloud Run job with runtime overrides from Workflows

This sample orchestrates a Cloud Run job using the Cloud Run v2 Workflows connector (`googleapis.run.v2.projects.locations.jobs.run`). It upgrades from the legacy Cloud Run v1 API to pass dynamic per-execution overrides (`taskCount`, `containerOverrides.args`, and `containerOverrides.env`) under a dedicated least-privilege service account.

The connector polls the long-running execution operation until completion and returns a summary map containing `execution_name`, `succeeded_count`, and `failed_count`.

## Prerequisites

Enable the Cloud Run and Workflows APIs and set your project and region:

```bash
export PROJECT_ID=$(gcloud config get-value project)
export REGION=us-central1

gcloud services enable run.googleapis.com workflows.googleapis.com
```

## 1. Create a target Cloud Run job

Create a sample job using the public Cloud Run job test image. Skip this step if you want to run an existing job in your project (for example, a job deployed from `parallel_processing/*/gcs_batch`).

```bash
gcloud run jobs create example-wf-target-job \
  --image=us-docker.pkg.dev/cloudrun/container/job:latest \
  --region="${REGION}"
```

## 2. Create a least-privilege service account

Create a dedicated service account for the workflow and grant it `roles/run.jobsExecutorWithOverrides` on the target job, `roles/run.viewer` on the project (to poll the long-running execution operation), and `roles/logging.logWriter` on the project:

```bash
export WF_SA_NAME=example-wf-run-job
export WF_SA_EMAIL="${WF_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud iam service-accounts create "${WF_SA_NAME}" \
  --display-name="Workflows Cloud Run job orchestrator"

gcloud run jobs add-iam-policy-binding example-wf-target-job \
  --region="${REGION}" \
  --member="serviceAccount:${WF_SA_EMAIL}" \
  --role="roles/run.jobsExecutorWithOverrides"

gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${WF_SA_EMAIL}" \
  --role="roles/run.viewer"

gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${WF_SA_EMAIL}" \
  --role="roles/logging.logWriter"
```

## 3. Deploy the workflow

Deploy `workflow.yaml` with the dedicated service account:

```bash
gcloud workflows deploy run-job-with-overrides \
  --location="${REGION}" \
  --source=workflow.yaml \
  --service-account="${WF_SA_EMAIL}"
```

## 4. Run the workflow with overrides

Pass `job_name` and optional runtime overrides (`location`, `task_count`, `container_args`, `batch_id`) in `--data`:

```bash
gcloud workflows run run-job-with-overrides \
  --location="${REGION}" \
  --data='{"job_name":"example-wf-target-job","task_count":2,"container_args":["--fail-rate=0"],"batch_id":"batch-2026-01"}'
```

## Cleanup

Delete the workflow, target job, and service account:

```bash
gcloud workflows delete run-job-with-overrides --location="${REGION}" --quiet
gcloud run jobs delete example-wf-target-job --region="${REGION}" --quiet
gcloud iam service-accounts delete "${WF_SA_EMAIL}" --quiet
```
