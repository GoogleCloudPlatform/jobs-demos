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

# [START cloudrun_jobs_browser_automation_screenshot_dockerfile]
# A custom Dockerfile is required because Puppeteer depends on headless Chromium
# and native OS libraries (fonts, shared graphics/audio libraries) that are not
# bundled by Google Cloud Buildpacks. The official Puppeteer image ships a
# matching Chromium binary and runs as the non-root `pptruser` account.
FROM ghcr.io/puppeteer/puppeteer:26.1.0

USER pptruser

WORKDIR /home/pptruser
RUN mkdir -p app
WORKDIR /home/pptruser/app

# Copy package manifests first to maximize Docker layer cache reuse.
COPY --chown=pptruser:pptruser package*.json ./

# Chromium is already installed in the base image; install production JS deps only.
ENV PUPPETEER_SKIP_DOWNLOAD=true
RUN npm install --omit=dev

# Copy application source files.
COPY --chown=pptruser:pptruser index.js ./

CMD ["node", "index.js"]
# [END cloudrun_jobs_browser_automation_screenshot_dockerfile]
