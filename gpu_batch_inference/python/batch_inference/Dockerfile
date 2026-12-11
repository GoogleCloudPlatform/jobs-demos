# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# [START cloudrun_jobs_gpu_batch_inference_dockerfile]
# A custom Dockerfile is used because GPU batch inference workloads rely on
# CUDA-compatible Python ML runtimes (such as PyTorch or vLLM) and native
# shared libraries that Google Cloud Buildpacks do not manage for NVIDIA L4
# GPUs. This default image keeps builds fast and deterministic with NumPy; to
# enable full CUDA PyTorch inference on L4 GPUs, swap the base image to an
# NVIDIA CUDA runtime image or install a pinned CUDA PyTorch wheel layer.
FROM python:3.14-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --system appuser && useradd --system --gid appuser --create-home appuser

WORKDIR /app

COPY --chown=appuser:appuser requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=appuser:appuser main.py ./

USER appuser

CMD ["python", "main.py"]
# [END cloudrun_jobs_gpu_batch_inference_dockerfile]
