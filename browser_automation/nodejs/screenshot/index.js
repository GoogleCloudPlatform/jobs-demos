// Copyright 2026 Google LLC
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//      http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

// [START cloudrun_jobs_browser_automation_screenshot]
import {pathToFileURL} from 'node:url';

const BLOCKED_HOSTS = new Set([
  'localhost',
  '0.0.0.0',
  '::',
  '::1',
  'metadata',
  'metadata.google.internal',
]);

export function validateUrl(rawUrl) {
  if (typeof rawUrl !== 'string' || rawUrl.trim().length === 0) {
    throw new Error('URL must be a non-empty string');
  }

  let parsed;
  try {
    parsed = new URL(rawUrl.trim());
  } catch {
    throw new Error(`Invalid URL: ${rawUrl}`);
  }

  if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') {
    throw new Error(
      `Unsupported URL protocol '${parsed.protocol}' for '${rawUrl}'; only http: and https: are allowed`
    );
  }

  const host = parsed.hostname
    .toLowerCase()
    .replace(/^\[|\]$/g, '')
    .replace(/\.+$/, '');

  if (
    BLOCKED_HOSTS.has(host) ||
    host.endsWith('.localhost') ||
    host.endsWith('.metadata.google.internal') ||
    host.startsWith('127.') ||
    host.startsWith('169.254.') ||
    host.startsWith('fe80:') ||
    host.startsWith('::ffff:127.') ||
    host.startsWith('::ffff:7f') ||
    host.startsWith('::ffff:169.254.') ||
    host.startsWith('::ffff:a9fe:')
  ) {
    throw new Error(`Blocked target host '${host}' in URL '${rawUrl}'`);
  }

  return parsed.href;
}

export function computeShard(urls, taskIndex, taskCount) {
  if (!Number.isInteger(taskCount) || taskCount < 1) {
    throw new RangeError(`taskCount must be >= 1, got ${taskCount}`);
  }
  if (!Number.isInteger(taskIndex) || taskIndex < 0 || taskIndex >= taskCount) {
    throw new RangeError(
      `taskIndex must be in [0, ${taskCount}), got ${taskIndex}`
    );
  }
  if (urls.length === 0) {
    return [];
  }
  const chunkSize = Math.ceil(urls.length / taskCount);
  const start = chunkSize * taskIndex;
  return urls.slice(start, start + chunkSize);
}

export async function buildStorageClient(apiEndpoint, StorageClass) {
  const Storage =
    StorageClass ?? (await import('@google-cloud/storage')).Storage;
  if (apiEndpoint) {
    return new Storage({
      apiEndpoint,
      useAuthWithCustomEndpoint: true,
    });
  }
  return new Storage();
}

async function defaultLaunchBrowser() {
  const {default: puppeteer} = await import('puppeteer');
  return puppeteer.launch({
    headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
}

export async function captureScreenshots({
  urls,
  outputBucket,
  outputPrefix = 'screenshots/',
  taskIndex = 0,
  taskCount = 1,
  apiEndpoint,
  storageClient,
  launchBrowser,
  now = () => new Date(),
}) {
  if (!outputBucket || !outputBucket.trim()) {
    throw new Error('OUTPUT_BUCKET environment variable is required');
  }
  if (!Array.isArray(urls) || urls.length === 0) {
    throw new Error('At least one URL must be provided');
  }

  const shard = computeShard(urls, taskIndex, taskCount).map(validateUrl);
  if (shard.length === 0) {
    console.log(
      `Task ${taskIndex}/${taskCount}: no URLs assigned to this task`
    );
    return [];
  }

  const storage = storageClient ?? (await buildStorageClient(apiEndpoint));
  const bucket = storage.bucket(outputBucket.trim());
  const browser = await (launchBrowser
    ? launchBrowser()
    : defaultLaunchBrowser());

  const uploaded = [];
  try {
    for (const [index, url] of shard.entries()) {
      const page = await browser.newPage();
      try {
        console.log(`Task ${taskIndex}/${taskCount}: navigating to ${url}`);
        await page.goto(url, {waitUntil: 'networkidle2'});
        const imageBuffer = await page.screenshot({fullPage: true});

        const timestamp = now().toISOString().replaceAll(/[:.]/g, '-');
        const objectName = `${outputPrefix}task-${taskIndex}-${index}-${timestamp}.png`;

        await bucket
          .file(objectName)
          .save(imageBuffer, {contentType: 'image/png'});
        console.log(
          `Task ${taskIndex}/${taskCount}: uploaded screenshot of ${url} -> gs://${outputBucket.trim()}/${objectName}`
        );
        uploaded.push({url, objectName});
      } finally {
        if (typeof page.close === 'function') {
          await page.close();
        }
      }
    }
  } finally {
    await browser.close();
  }

  return uploaded;
}
// [END cloudrun_jobs_browser_automation_screenshot]

export async function main(
  argv = process.argv.slice(2),
  env = process.env,
  deps = {}
) {
  const outputBucket = (env.OUTPUT_BUCKET || '').trim();
  if (!outputBucket) {
    throw new Error('OUTPUT_BUCKET environment variable is required');
  }

  const outputPrefix = env.OUTPUT_PREFIX ?? 'screenshots/';
  const apiEndpoint = (env.STORAGE_API_ENDPOINT || '').trim() || undefined;
  const taskIndex = Number.parseInt(env.CLOUD_RUN_TASK_INDEX || '0', 10);
  const taskCount = Number.parseInt(env.CLOUD_RUN_TASK_COUNT || '1', 10);

  const cliUrls = argv.map(u => u.trim()).filter(Boolean);
  const envUrls = (env.URLS || '')
    .split(/[,\s]+/)
    .map(u => u.trim())
    .filter(Boolean);
  const urls = cliUrls.length > 0 ? cliUrls : envUrls;

  if (urls.length === 0) {
    throw new Error(
      'At least one URL must be provided as an argument or via the URLS environment variable'
    );
  }

  return captureScreenshots({
    urls,
    outputBucket,
    outputPrefix,
    taskIndex,
    taskCount,
    apiEndpoint,
    ...deps,
  });
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(process.argv[1]).href
) {
  main().catch(err => {
    console.error(`error: ${err.message}`);
    process.exitCode = 1;
  });
}
