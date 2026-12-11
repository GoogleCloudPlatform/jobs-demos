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

// [START cloudrun_jobs_parallel_processing_gcs_batch]
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {Storage} from '@google-cloud/storage';

export function computeShard(lines, taskIndex, taskCount) {
  if (!Number.isInteger(taskCount) || taskCount < 1) {
    throw new RangeError(`taskCount must be >= 1, got ${taskCount}`);
  }
  if (!Number.isInteger(taskIndex) || taskIndex < 0 || taskIndex >= taskCount) {
    throw new RangeError(
      `taskIndex must be in [0, ${taskCount}), got ${taskIndex}`
    );
  }
  if (lines.length === 0) {
    return [];
  }
  const chunkSize = Math.ceil(lines.length / taskCount);
  const start = chunkSize * taskIndex;
  return lines.slice(start, start + chunkSize);
}

export function processLines(lines) {
  let lastDigest = '';
  for (const line of lines) {
    lastDigest = createHash('sha256').update(line, 'utf8').digest('hex');
  }
  return {count: lines.length, lastDigest};
}

export function buildStorageClient(apiEndpoint) {
  if (apiEndpoint) {
    return new Storage({
      apiEndpoint,
      useAuthWithCustomEndpoint: true,
    });
  }
  return new Storage();
}

export async function runTask(
  storage,
  {inputBucket, inputFile, outputPrefix, taskIndex, taskCount}
) {
  const bucket = storage.bucket(inputBucket);
  const outputName = `${outputPrefix}task-${taskIndex}.json`;

  try {
    const [rawBuffer] = await bucket.file(inputFile).download();
    const lines = rawBuffer
      .toString('utf8')
      .replaceAll('\r\n', '\n')
      .split('\n')
      .filter(line => line.length > 0);

    const shard = computeShard(lines, taskIndex, taskCount);
    const {count, lastDigest} = processLines(shard);

    const result = {
      task_index: taskIndex,
      task_count: taskCount,
      lines_processed: count,
      last_digest: lastDigest,
    };
    await bucket
      .file(outputName)
      .save(JSON.stringify(result), {contentType: 'application/json'});

    console.log(
      `Task ${taskIndex}/${taskCount}: processed ${count} line(s) from ` +
        `gs://${inputBucket}/${inputFile} -> gs://${inputBucket}/${outputName}`
    );
  } catch (err) {
    if (err.code === 404) {
      console.error(
        `error: object '${inputFile}' not found in bucket '${inputBucket}': ${err.message}`
      );
    } else {
      console.error(
        `error: failed to process 'gs://${inputBucket}/${inputFile}': ${err.message}`
      );
    }
    throw err;
  }
}
// [END cloudrun_jobs_parallel_processing_gcs_batch]

export async function main(env = process.env) {
  const inputBucket = (env.INPUT_BUCKET || '').trim();
  if (!inputBucket) {
    throw new Error('INPUT_BUCKET environment variable is required');
  }

  const inputFile = env.INPUT_FILE || 'input_file.txt';
  const outputPrefix = env.OUTPUT_PREFIX || 'results/';
  const apiEndpoint = (env.STORAGE_API_ENDPOINT || '').trim() || undefined;
  const taskIndex = Number.parseInt(env.CLOUD_RUN_TASK_INDEX || '0', 10);
  const taskCount = Number.parseInt(env.CLOUD_RUN_TASK_COUNT || '1', 10);

  const storage = buildStorageClient(apiEndpoint);
  await runTask(storage, {
    inputBucket,
    inputFile,
    outputPrefix,
    taskIndex,
    taskCount,
  });
}

if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(process.argv[1]).href
) {
  main().catch(err => {
    if (!err.code) {
      console.error(`error: ${err.message}`);
    }
    process.exitCode = 1;
  });
}
