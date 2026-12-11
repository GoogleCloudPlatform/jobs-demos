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

import assert from 'node:assert/strict';
import test from 'node:test';

import {
  buildStorageClient,
  captureScreenshots,
  computeShard,
  main,
  validateUrl,
} from './index.js';

function createFakeStorage() {
  const uploads = [];
  let bucketCreated = false;
  let madePublic = false;

  const storageClient = {
    createBucket() {
      bucketCreated = true;
      throw new Error('createBucket must never be called');
    },
    bucket(bucketName) {
      return {
        file(objectName) {
          return {
            async save(buffer, options) {
              uploads.push({bucketName, objectName, buffer, options});
            },
            makePublic() {
              madePublic = true;
              throw new Error('makePublic must never be called');
            },
          };
        },
      };
    },
  };

  return {
    storageClient,
    uploads,
    wasBucketCreated: () => bucketCreated,
    wasMadePublic: () => madePublic,
  };
}

function createFakeBrowser({failOnUrl} = {}) {
  const visited = [];
  let closed = false;
  let pagesClosed = 0;

  const launchBrowser = async () => ({
    async newPage() {
      return {
        async goto(url, options) {
          visited.push({url, options});
          if (failOnUrl && url === failOnUrl) {
            throw new Error(`Navigation failed for ${url}`);
          }
        },
        async screenshot(options) {
          assert.deepEqual(options, {fullPage: true});
          return Buffer.from('fake-png-bytes');
        },
        async close() {
          pagesClosed += 1;
        },
      };
    },
    async close() {
      closed = true;
    },
  });

  return {
    launchBrowser,
    visited,
    isClosed: () => closed,
    getPagesClosed: () => pagesClosed,
  };
}

test('validateUrl accepts http and https URLs', () => {
  assert.equal(validateUrl('https://example.com'), 'https://example.com/');
  assert.equal(
    validateUrl('http://cloud.google.com/run'),
    'http://cloud.google.com/run'
  );
});

test('validateUrl rejects unsafe protocols and SSRF targets', () => {
  const blocked = [
    '',
    'not-a-url',
    'file:///etc/passwd',
    'javascript:alert(1)',
    'data:text/html,<h1>hi</h1>',
    'http://localhost:8080',
    'http://sub.localhost/admin',
    'http://127.0.0.1/secret',
    'http://127.1/secret',
    'http://0.0.0.0/',
    'http://[::1]/',
    'http://169.254.169.254/computeMetadata/v1/',
    'http://metadata.google.internal/computeMetadata/v1/',
    'http://metadata/',
  ];

  for (const url of blocked) {
    assert.throws(
      () => validateUrl(url),
      /Invalid URL|URL must be|Unsupported URL protocol|Blocked target host/,
      `Expected validateUrl(${JSON.stringify(url)}) to throw`
    );
  }
});

test('computeShard partitions URLs across tasks and validates bounds', () => {
  const urls = [
    'https://example.com/1',
    'https://example.com/2',
    'https://example.com/3',
  ];
  assert.deepEqual(computeShard(urls, 0, 2), [
    'https://example.com/1',
    'https://example.com/2',
  ]);
  assert.deepEqual(computeShard(urls, 1, 2), ['https://example.com/3']);
  assert.deepEqual(computeShard(urls, 2, 3), ['https://example.com/3']);
  assert.deepEqual(computeShard(urls, 3, 4), []);
  assert.throws(() => computeShard(urls, 0, 0), RangeError);
  assert.throws(() => computeShard(urls, 2, 2), RangeError);
  assert.throws(() => computeShard(urls, -1, 2), RangeError);
});

test('captureScreenshots shards URLs, captures PNGs, and uploads privately', async () => {
  const storage = createFakeStorage();
  const browser = createFakeBrowser();
  const fixedNow = () => new Date('2026-01-15T12:00:00.000Z');

  const results = await captureScreenshots({
    urls: [
      'https://example.com/a',
      'https://example.com/b',
      'https://example.com/c',
    ],
    outputBucket: 'example-private-bucket',
    outputPrefix: 'captures/',
    taskIndex: 1,
    taskCount: 2,
    storageClient: storage.storageClient,
    launchBrowser: browser.launchBrowser,
    now: fixedNow,
  });

  assert.equal(browser.isClosed(), true);
  assert.equal(browser.getPagesClosed(), 1);
  assert.equal(storage.wasBucketCreated(), false);
  assert.equal(storage.wasMadePublic(), false);
  assert.deepEqual(
    browser.visited.map(v => v.url),
    ['https://example.com/c']
  );

  assert.equal(storage.uploads.length, 1);
  assert.equal(storage.uploads[0].bucketName, 'example-private-bucket');
  assert.equal(
    storage.uploads[0].objectName,
    'captures/task-1-0-2026-01-15T12-00-00-000Z.png'
  );
  assert.deepEqual(storage.uploads[0].options, {contentType: 'image/png'});
  assert.deepEqual(storage.uploads[0].buffer, Buffer.from('fake-png-bytes'));
  assert.deepEqual(results, [
    {
      url: 'https://example.com/c',
      objectName: 'captures/task-1-0-2026-01-15T12-00-00-000Z.png',
    },
  ]);
});

test('captureScreenshots skips browser launch when task shard is empty', async () => {
  let launched = false;
  const storage = createFakeStorage();

  const results = await captureScreenshots({
    urls: ['https://example.com/only-one'],
    outputBucket: 'example-private-bucket',
    taskIndex: 1,
    taskCount: 2,
    storageClient: storage.storageClient,
    launchBrowser: async () => {
      launched = true;
      throw new Error('Browser should not launch for empty shard');
    },
  });

  assert.deepEqual(results, []);
  assert.equal(launched, false);
  assert.equal(storage.uploads.length, 0);
});

test('captureScreenshots closes browser and propagates navigation errors', async () => {
  const storage = createFakeStorage();
  const browser = createFakeBrowser({failOnUrl: 'https://example.com/fail'});

  await assert.rejects(
    () =>
      captureScreenshots({
        urls: ['https://example.com/fail'],
        outputBucket: 'example-private-bucket',
        storageClient: storage.storageClient,
        launchBrowser: browser.launchBrowser,
      }),
    /Navigation failed/
  );

  assert.equal(browser.isClosed(), true);
  assert.equal(browser.getPagesClosed(), 1);
  assert.equal(storage.uploads.length, 0);
});

test('captureScreenshots rejects SSRF URLs before launching browser', async () => {
  let launched = false;
  const storage = createFakeStorage();

  await assert.rejects(
    () =>
      captureScreenshots({
        urls: ['http://169.254.169.254/computeMetadata/v1/'],
        outputBucket: 'example-private-bucket',
        storageClient: storage.storageClient,
        launchBrowser: async () => {
          launched = true;
          throw new Error('Browser should not launch for blocked URL');
        },
      }),
    /Blocked target host/
  );

  assert.equal(launched, false);
});

test('buildStorageClient configures custom STORAGE_API_ENDPOINT', async () => {
  class FakeStorage {
    constructor(options) {
      this.options = options;
    }
  }

  const customClient = await buildStorageClient(
    'https://storage.us-central1.rep.googleapis.com',
    FakeStorage
  );
  assert.deepEqual(customClient.options, {
    apiEndpoint: 'https://storage.us-central1.rep.googleapis.com',
    useAuthWithCustomEndpoint: true,
  });

  const defaultClient = await buildStorageClient(undefined, FakeStorage);
  assert.equal(defaultClient.options, undefined);
});

test('main validates required OUTPUT_BUCKET and URLs', async () => {
  await assert.rejects(() => main(['https://example.com'], {}), /OUTPUT_BUCKET/);
  await assert.rejects(
    () => main([], {OUTPUT_BUCKET: 'example-bucket'}),
    /At least one URL/
  );
});

test('main reads URLS env var fallback and passes task config', async () => {
  const storage = createFakeStorage();
  const browser = createFakeBrowser();

  const results = await main(
    [],
    {
      OUTPUT_BUCKET: 'example-bucket',
      URLS: 'https://example.com/1,https://example.com/2',
      CLOUD_RUN_TASK_INDEX: '0',
      CLOUD_RUN_TASK_COUNT: '2',
    },
    {
      storageClient: storage.storageClient,
      launchBrowser: browser.launchBrowser,
      now: () => new Date('2026-01-15T00:00:00.000Z'),
    }
  );

  assert.equal(results.length, 1);
  assert.equal(results[0].url, 'https://example.com/1');
});
