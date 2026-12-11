# GPU Batch Inference Cloud Run Job (Python)

Runs sharded batch inference across Cloud Run job tasks (`CLOUD_RUN_TASK_INDEX` / `CLOUD_RUN_TASK_COUNT`) backed by NVIDIA L4 GPUs. Each task reads JSONL prompts from a private Cloud Storage bucket, selects CUDA when PyTorch detects a GPU (falling back to deterministic NumPy scoring on CPU), flushes partial results on `SIGTERM`, and writes per-task JSONL output to a private Cloud Storage prefix.

## Architecture

1. Cloud Run jobs launches `N` parallel tasks with `CLOUD_RUN_TASK_INDEX` and `CLOUD_RUN_TASK_COUNT`.
2. Each task downloads the input JSONL object from `INPUT_BUCKET` and takes its deterministic modulo shard.
3. `select_device()` uses `cuda` when `torch.cuda.is_available()` is true, or falls back to `cpu` with NumPy so unit tests and non-GPU environments run without downloading gated model weights.
4. `score_batch()` processes prompts in batches (`BATCH_SIZE`). If Cloud Run sends `SIGTERM`, the task flushes completed batches to `OUTPUT_BUCKET` and exits non-zero so Cloud Run retries the task.

## Why a custom Dockerfile is used

GPU inference containers typically bundle CUDA user-space libraries and pinned ML wheels (PyTorch, vLLM, or TensorRT) that Google Cloud Buildpacks do not manage. The included `Dockerfile` builds a minimal non-root Python 3.12 image for fast CI builds and shows where to add a CUDA PyTorch layer for full LLM workloads on NVIDIA L4 GPUs.

## Environment variables

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `INPUT_BUCKET` | Yes | — | Private Cloud Storage bucket containing the input JSONL file. |
| `INPUT_OBJECT` | Yes | — | Object name of the input JSONL file (for example, `prompts/input.jsonl`). |
| `OUTPUT_BUCKET` | Yes | — | Private Cloud Storage bucket for per-task JSONL results. |
| `OUTPUT_PREFIX` | No | `results/` | Object prefix for `task-<index>.jsonl` output files. |
| `BATCH_SIZE` | No | `16` | Number of prompts scored per batch before checking for `SIGTERM`. |
| `STORAGE_API_ENDPOINT` | No | — | Optional custom Cloud Storage endpoint (such as a regional or Private Service Connect endpoint). |
| `CLOUD_RUN_TASK_INDEX` | No | `0` | Zero-based task index set automatically by Cloud Run jobs. |
| `CLOUD_RUN_TASK_COUNT` | No | `1` | Total task count set automatically by Cloud Run jobs. |

## Deploy and run

```bash
PROJECT_ID=$(gcloud config get project)
REGION=us-central1
BUCKET_NAME="gpu-inference-${PROJECT_ID}-$(openssl rand -hex 2)"
SA_NAME="gpu-inference-runner"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/cloud-run-source-deploy/gpu-batch-inference:latest"

# Create a private bucket with uniform bucket-level access (no public ACLs)
gcloud storage buckets create "gs://${BUCKET_NAME}" \
  --location="${REGION}" \
  --uniform-bucket-level-access \
  --public-access-prevention

# Upload a sample JSONL prompt file
cat <<'EOF' | gcloud storage cp - "gs://${BUCKET_NAME}/prompts/input.jsonl"
{"id": "prompt-1", "prompt": "Summarize the Cloud Run GPU pricing model."}
{"id": "prompt-2", "prompt": "How does Cloud Run jobs shard tasks?"}
{"id": "prompt-3", "prompt": "Explain SIGTERM handling in batch workers."}
{"id": "prompt-4", "prompt": "List best practices for private GCS buckets."}
EOF

# Create a dedicated least-privilege service account scoped to the bucket
gcloud iam service-accounts create "${SA_NAME}" \
  --display-name="GPU batch inference job runner"

gcloud storage buckets add-iam-policy-binding "gs://${BUCKET_NAME}" \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/storage.objectUser"

# Build the container image with Cloud Build
gcloud builds submit --tag "${IMAGE_URI}" .

# Deploy and execute the Cloud Run job on NVIDIA L4 GPUs
gcloud run jobs deploy gpu-batch-inference \
  --image="${IMAGE_URI}" \
  --region="${REGION}" \
  --service-account="${SA_EMAIL}" \
  --gpu=1 \
  --gpu-type=nvidia-l4 \
  --no-gpu-zonal-redundancy \
  --cpu=4 \
  --memory=16Gi \
  --tasks=2 \
  --set-env-vars="INPUT_BUCKET=${BUCKET_NAME},INPUT_OBJECT=prompts/input.jsonl,OUTPUT_BUCKET=${BUCKET_NAME},OUTPUT_PREFIX=results/"

gcloud run jobs execute gpu-batch-inference --region="${REGION}" --wait
```

## Run unit tests locally

```bash
pytest main_test.py
```

## Cleanup

```bash
gcloud run jobs delete gpu-batch-inference --region="${REGION}" --quiet
gcloud storage rm --recursive "gs://${BUCKET_NAME}"
gcloud iam service-accounts delete "${SA_EMAIL}" --quiet
```
