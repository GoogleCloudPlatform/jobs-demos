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

// [START cloudrun_jobs_checkpointing_gcs_checkpoint]
package com.example.run;

import com.google.cloud.storage.BlobId;
import com.google.cloud.storage.BlobInfo;
import com.google.cloud.storage.Storage;
import com.google.cloud.storage.StorageException;
import com.google.cloud.storage.StorageOptions;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.OptionalInt;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Cloud Run job worker that checkpoints per-step progress to Cloud Storage. */
public final class GcsCheckpointJob {

  private static final Pattern COMPLETED_STEP_PATTERN =
      Pattern.compile("\"completed_step\"\\s*:\\s*(\\d+)");

  public record Checkpoint(
      int taskIndex, int taskAttempt, int completedStep, int totalSteps, String status) {
    public String toJson() {
      return String.format(
          "{\"task_index\":%d,\"task_attempt\":%d,\"completed_step\":%d,"
              + "\"total_steps\":%d,\"status\":\"%s\"}",
          taskIndex, taskAttempt, completedStep, totalSteps, status);
    }

    public static int parseCompletedStep(String json) {
      Matcher matcher = COMPLETED_STEP_PATTERN.matcher(json);
      if (!matcher.find()) {
        return 0;
      }
      return Integer.parseInt(matcher.group(1));
    }
  }

  public interface CheckpointStore {
    OptionalInt loadCompletedStep(String objectName);

    void save(String objectName, Checkpoint checkpoint);
  }

  static final class GcsCheckpointStore implements CheckpointStore {
    private final Storage storage;
    private final String bucketName;

    GcsCheckpointStore(Storage storage, String bucketName) {
      this.storage = storage;
      this.bucketName = bucketName;
    }

    @Override
    public OptionalInt loadCompletedStep(String objectName) {
      try {
        byte[] raw = storage.readAllBytes(bucketName, objectName);
        String json = new String(raw, StandardCharsets.UTF_8);
        return OptionalInt.of(Checkpoint.parseCompletedStep(json));
      } catch (StorageException err) {
        if (err.getCode() == 404) {
          return OptionalInt.empty();
        }
        System.err.printf(
            "error: failed to access checkpoint 'gs://%s/%s': %s%n",
            bucketName, objectName, err.getMessage());
        throw err;
      }
    }

    @Override
    public void save(String objectName, Checkpoint checkpoint) {
      try {
        BlobInfo blobInfo =
            BlobInfo.newBuilder(BlobId.of(bucketName, objectName))
                .setContentType("application/json")
                .build();
        storage.create(blobInfo, checkpoint.toJson().getBytes(StandardCharsets.UTF_8));
      } catch (StorageException err) {
        System.err.printf(
            "error: failed to save checkpoint 'gs://%s/%s': %s%n",
            bucketName, objectName, err.getMessage());
        throw err;
      }
    }
  }

  public static void validateTaskConfig(
      String checkpointBucket,
      int taskIndex,
      int taskCount,
      int taskAttempt,
      int totalSteps,
      Integer failAtStep) {
    if (checkpointBucket == null || checkpointBucket.isBlank()) {
      throw new IllegalArgumentException("CHECKPOINT_BUCKET environment variable is required");
    }
    if (taskCount < 1) {
      throw new IllegalArgumentException("taskCount must be >= 1, got " + taskCount);
    }
    if (taskIndex < 0 || taskIndex >= taskCount) {
      throw new IllegalArgumentException(
          "taskIndex must be in [0, " + taskCount + "), got " + taskIndex);
    }
    if (taskAttempt < 0) {
      throw new IllegalArgumentException("taskAttempt must be >= 0, got " + taskAttempt);
    }
    if (totalSteps < 1) {
      throw new IllegalArgumentException("totalSteps must be >= 1, got " + totalSteps);
    }
    if (failAtStep != null && (failAtStep < 1 || failAtStep > totalSteps)) {
      throw new IllegalArgumentException(
          "failAtStep must be in [1, " + totalSteps + "], got " + failAtStep);
    }
  }

  public static Checkpoint runTask(
      CheckpointStore store,
      String checkpointBucket,
      String checkpointPrefix,
      int taskIndex,
      int taskCount,
      int taskAttempt,
      int totalSteps,
      Integer failAtStep,
      AtomicBoolean shutdownRequested) {
    validateTaskConfig(
        checkpointBucket, taskIndex, taskCount, taskAttempt, totalSteps, failAtStep);

    String objectName = checkpointPrefix + "task-" + taskIndex + ".json";
    int completedStep = store.loadCompletedStep(objectName).orElse(0);

    if (completedStep >= totalSteps) {
      Checkpoint completed =
          new Checkpoint(taskIndex, taskAttempt, completedStep, totalSteps, "completed");
      System.out.printf(
          "Task %d/%d (attempt %d): already completed (%d/%d) at gs://%s/%s%n",
          taskIndex, taskCount, taskAttempt, completedStep, totalSteps, checkpointBucket,
          objectName);
      return completed;
    }

    System.out.printf(
        "Task %d/%d (attempt %d): resuming from step %d/%d%n",
        taskIndex, taskCount, taskAttempt, completedStep, totalSteps);

    Checkpoint last =
        new Checkpoint(taskIndex, taskAttempt, completedStep, totalSteps, "in_progress");

    for (int step = completedStep + 1; step <= totalSteps; step++) {
      if (shutdownRequested != null && shutdownRequested.get()) {
        Checkpoint interrupted =
            new Checkpoint(taskIndex, taskAttempt, completedStep, totalSteps, "interrupted");
        store.save(objectName, interrupted);
        System.err.printf(
            "error: task %d interrupted by SIGTERM after step %d/%d; flushed checkpoint to"
                + " gs://%s/%s%n",
            taskIndex, completedStep, totalSteps, checkpointBucket, objectName);
        throw new IllegalStateException(
            "Task " + taskIndex + " interrupted by SIGTERM after step " + completedStep);
      }

      if (failAtStep != null && step == failAtStep && taskAttempt == 0) {
        System.err.printf(
            "error: task %d simulated transient failure at step %d on attempt %d (checkpoint"
                + " saved at step %d)%n",
            taskIndex, step, taskAttempt, completedStep);
        throw new IllegalStateException(
            "Simulated transient failure at step " + step + " on attempt " + taskAttempt);
      }

      completedStep = step;
      String status = completedStep == totalSteps ? "completed" : "in_progress";
      last = new Checkpoint(taskIndex, taskAttempt, completedStep, totalSteps, status);
      store.save(objectName, last);
      System.out.printf(
          "Task %d/%d (attempt %d): saved step %d/%d (%s) to gs://%s/%s%n",
          taskIndex, taskCount, taskAttempt, completedStep, totalSteps, status, checkpointBucket,
          objectName);
    }

    return last;
  }
  // [END cloudrun_jobs_checkpointing_gcs_checkpoint]

  public static void execute(Map<String, String> env) {
    String checkpointBucket = env.getOrDefault("CHECKPOINT_BUCKET", "").trim();
    if (checkpointBucket.isEmpty()) {
      System.err.println("error: CHECKPOINT_BUCKET environment variable is required");
      throw new IllegalArgumentException("CHECKPOINT_BUCKET environment variable is required");
    }

    String checkpointPrefix = env.getOrDefault("CHECKPOINT_PREFIX", "checkpoints/");
    int totalSteps = Integer.parseInt(env.getOrDefault("TOTAL_STEPS", "5").trim());
    String rawFailAtStep = env.getOrDefault("FAIL_AT_STEP", "").trim();
    Integer failAtStep = rawFailAtStep.isEmpty() ? null : Integer.parseInt(rawFailAtStep);
    int taskIndex = Integer.parseInt(env.getOrDefault("CLOUD_RUN_TASK_INDEX", "0").trim());
    int taskCount = Integer.parseInt(env.getOrDefault("CLOUD_RUN_TASK_COUNT", "1").trim());
    int taskAttempt = Integer.parseInt(env.getOrDefault("CLOUD_RUN_TASK_ATTEMPT", "0").trim());

    AtomicBoolean shutdownRequested = new AtomicBoolean(false);
    CountDownLatch workerFinished = new CountDownLatch(1);
    Thread shutdownHook =
        new Thread(
            () -> {
              shutdownRequested.set(true);
              try {
                workerFinished.await(5, TimeUnit.SECONDS);
              } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
              }
            });
    Runtime.getRuntime().addShutdownHook(shutdownHook);

    try (Storage storage = StorageOptions.getDefaultInstance().getService()) {
      CheckpointStore store = new GcsCheckpointStore(storage, checkpointBucket);
      runTask(
          store,
          checkpointBucket,
          checkpointPrefix,
          taskIndex,
          taskCount,
          taskAttempt,
          totalSteps,
          failAtStep,
          shutdownRequested);
    } catch (RuntimeException err) {
      throw err;
    } catch (Exception err) {
      System.err.printf("error: failed to close storage client: %s%n", err.getMessage());
      throw new IllegalStateException("Failed to close storage client", err);
    } finally {
      workerFinished.countDown();
      try {
        Runtime.getRuntime().removeShutdownHook(shutdownHook);
      } catch (IllegalStateException ignored) {
        // JVM is already shutting down due to SIGTERM.
      }
    }
  }

  public static void main(String[] args) {
    // Propagating an unchecked exception exits with status 1 without System.exit.
    execute(System.getenv());
  }
}
