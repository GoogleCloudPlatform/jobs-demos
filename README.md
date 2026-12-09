# Cloud Run Jobs demos

[Cloud Run jobs](https://cloud.google.com/run/docs/create-jobs) run containerized batch workloads to completion without managing servers.

This repository provides runnable, multi-product Cloud Run jobs samples organized by use case, language, and feature area.

## Repository structure

New samples follow a consistent `<scope>/<language>/<feature_area>/` hierarchy across Python, Go, Node.js, and Java, paired with shared maintenance metadata:

- `<scope>/<language>/<feature_area>/`: Self-contained Cloud Run job samples (built with Google Cloud Buildpacks unless OS-level dependencies require a custom `Dockerfile`).
- `.maintenance/use_cases/`: JSON manifest index (`index.json` and per-scope manifests) mapping each use case to its language samples and prerequisite fixture.
- `.maintenance/fixtures/`: Shared Terraform fixtures that provision prerequisite Google Cloud resources for end-to-end validation.

## Security defaults

All new samples and fixtures follow least-privilege defaults:

- Cloud Storage buckets enforce `uniform_bucket_level_access = true` and `public_access_prevention = "enforced"` (`--uniform-bucket-level-access --public-access-prevention`).
- Jobs run under dedicated, user-managed service accounts with resource-scoped IAM roles rather than the default Compute Engine service account or project-wide admin roles.
- Container builds target Artifact Registry (`pkg.dev`) via Cloud Buildpacks (`gcloud run jobs deploy --source=.`).

## Samples

| Sample | Languages | Description |
| --- | --- | --- |
| Parallel Processing (`gcs_batch`) | [Python](./parallel_processing/python/gcs_batch/), [Go](./parallel_processing/go/gcs_batch/), [Node.js](./parallel_processing/nodejs/gcs_batch/), [Java](./parallel_processing/java/gcs_batch/) | Shard and process a private Cloud Storage file across parallel Cloud Run job tasks (with optional custom `STORAGE_API_ENDPOINT` support). |
| [Screenshot](./screenshot/) | Node.js | Create a Cloud Run job to take screenshots of web pages. |
| [Parallel Processing](./parallel-processing/) | Python | Use `CLOUD_RUN_TASK_INDEX` and `CLOUD_RUN_TASK_COUNT` to process a Cloud Storage file in parallel. |

## Contributing changes

Bug fixes and sample improvements are welcome via pull requests or GitHub issues. See [CONTRIBUTING.md](CONTRIBUTING.md) for details.

## Licensing

Code in this repository is licensed under Apache 2.0. See [LICENSE](LICENSE).

This is not an official Google product.
