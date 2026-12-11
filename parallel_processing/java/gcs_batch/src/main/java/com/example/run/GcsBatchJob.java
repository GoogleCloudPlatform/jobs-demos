/*
 * Copyright 2026 Google LLC
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *      http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

// [START cloudrun_jobs_parallel_processing_gcs_batch]
package com.example.run;

import com.google.cloud.storage.BlobId;
import com.google.cloud.storage.BlobInfo;
import com.google.cloud.storage.Storage;
import com.google.cloud.storage.StorageException;
import com.google.cloud.storage.StorageOptions;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;

/** Cloud Run job worker that shards and processes a Cloud Storage text file. */
public final class GcsBatchJob {

  public record TaskSummary(
      int taskIndex, int taskCount, int linesProcessed, String lastDigest) {
    public String toJson() {
      return String.format(
          "{\"task_index\":%d,\"task_count\":%d,\"lines_processed\":%d,\"last_digest\":\"%s\"}",
          taskIndex, taskCount, linesProcessed, lastDigest);
    }
  }

  public static List<String> computeShard(List<String> lines, int taskIndex, int taskCount) {
    if (taskCount < 1) {
      throw new IllegalArgumentException("taskCount must be >= 1, got " + taskCount);
    }
    if (taskIndex < 0 || taskIndex >= taskCount) {
      throw new IllegalArgumentException(
          "taskIndex must be in [0, " + taskCount + "), got " + taskIndex);
    }
    if (lines.isEmpty()) {
      return List.of();
    }
    int chunkSize = (int) Math.ceil((double) lines.size() / taskCount);
    int start = chunkSize * taskIndex;
    if (start >= lines.size()) {
      return List.of();
    }
    int end = Math.min(start + chunkSize, lines.size());
    return lines.subList(start, end);
  }

  public static String sha256Hex(String input) {
    try {
      MessageDigest md = MessageDigest.getInstance("SHA-256");
      return HexFormat.of().formatHex(md.digest(input.getBytes(StandardCharsets.UTF_8)));
    } catch (NoSuchAlgorithmException e) {
      throw new IllegalStateException("SHA-256 unavailable", e);
    }
  }

  public static TaskSummary processShard(List<String> shard, int taskIndex, int taskCount) {
    String lastDigest = "";
    for (String line : shard) {
      lastDigest = sha256Hex(line);
    }
    return new TaskSummary(taskIndex, taskCount, shard.size(), lastDigest);
  }

  public static Storage buildStorageClient(String apiEndpoint) {
    StorageOptions.Builder builder = StorageOptions.newBuilder();
    if (apiEndpoint != null && !apiEndpoint.isBlank()) {
      builder.setHost(apiEndpoint.trim());
    }
    return builder.build().getService();
  }

  public static void runTask(
      Storage storage,
      String inputBucket,
      String inputFile,
      String outputPrefix,
      int taskIndex,
      int taskCount) {
    String outputName = outputPrefix + "task-" + taskIndex + ".json";
    try {
      byte[] raw = storage.readAllBytes(inputBucket, inputFile);
      List<String> lines =
          new String(raw, StandardCharsets.UTF_8)
              .replace("\r\n", "\n")
              .lines()
              .filter(line -> !line.isEmpty())
              .toList();

      List<String> shard = computeShard(lines, taskIndex, taskCount);
      TaskSummary summary = processShard(shard, taskIndex, taskCount);

      BlobInfo blobInfo =
          BlobInfo.newBuilder(BlobId.of(inputBucket, outputName))
              .setContentType("application/json")
              .build();
      storage.create(blobInfo, summary.toJson().getBytes(StandardCharsets.UTF_8));

      System.out.printf(
          "Task %d/%d: processed %d line(s) from gs://%s/%s -> gs://%s/%s%n",
          taskIndex, taskCount, summary.linesProcessed(), inputBucket, inputFile, inputBucket,
          outputName);
    } catch (StorageException err) {
      if (err.getCode() == 404) {
        System.err.printf(
            "error: object '%s' not found in bucket '%s': %s%n",
            inputFile, inputBucket, err.getMessage());
      } else {
        System.err.printf(
            "error: failed to process 'gs://%s/%s': %s%n",
            inputBucket, inputFile, err.getMessage());
      }
      throw err;
    }
  }
  // [END cloudrun_jobs_parallel_processing_gcs_batch]

  public static void execute(Map<String, String> env) {
    String inputBucket = env.getOrDefault("INPUT_BUCKET", "").trim();
    if (inputBucket.isEmpty()) {
      System.err.println("error: INPUT_BUCKET environment variable is required");
      throw new IllegalArgumentException("INPUT_BUCKET environment variable is required");
    }
    String inputFile = env.getOrDefault("INPUT_FILE", "input_file.txt");
    String outputPrefix = env.getOrDefault("OUTPUT_PREFIX", "results/");
    String apiEndpoint = env.getOrDefault("STORAGE_API_ENDPOINT", "").trim();
    int taskIndex = Integer.parseInt(env.getOrDefault("CLOUD_RUN_TASK_INDEX", "0").trim());
    int taskCount = Integer.parseInt(env.getOrDefault("CLOUD_RUN_TASK_COUNT", "1").trim());

    try (Storage storage = buildStorageClient(apiEndpoint)) {
      runTask(storage, inputBucket, inputFile, outputPrefix, taskIndex, taskCount);
    } catch (RuntimeException err) {
      throw err;
    } catch (Exception err) {
      System.err.printf("error: failed to close storage client: %s%n", err.getMessage());
      throw new IllegalStateException("Failed to close storage client", err);
    }
  }

  public static void main(String[] args) {
    // Propagating an unchecked exception exits with status 1 without System.exit.
    execute(System.getenv());
  }
}
