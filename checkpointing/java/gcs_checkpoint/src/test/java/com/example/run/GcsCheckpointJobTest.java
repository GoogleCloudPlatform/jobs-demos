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

package com.example.run;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.HashMap;
import java.util.Map;
import java.util.OptionalInt;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

final class GcsCheckpointJobTest {

  private static final class MemoryCheckpointStore implements GcsCheckpointJob.CheckpointStore {
    private final Map<String, String> objects = new HashMap<>();

    @Override
    public OptionalInt loadCompletedStep(String objectName) {
      String raw = objects.get(objectName);
      if (raw == null) {
        return OptionalInt.empty();
      }
      return OptionalInt.of(GcsCheckpointJob.Checkpoint.parseCompletedStep(raw));
    }

    @Override
    public void save(String objectName, GcsCheckpointJob.Checkpoint checkpoint) {
      objects.put(objectName, checkpoint.toJson());
    }
  }

  @Test
  void validateTaskConfigRejectsInvalidBounds() {
    assertThrows(
        IllegalArgumentException.class,
        () -> GcsCheckpointJob.validateTaskConfig("", 0, 1, 0, 5, null));
    assertThrows(
        IllegalArgumentException.class,
        () -> GcsCheckpointJob.validateTaskConfig("example-bucket", 0, 0, 0, 5, null));
    assertThrows(
        IllegalArgumentException.class,
        () -> GcsCheckpointJob.validateTaskConfig("example-bucket", 2, 2, 0, 5, null));
    assertThrows(
        IllegalArgumentException.class,
        () -> GcsCheckpointJob.validateTaskConfig("example-bucket", 0, 1, -1, 5, null));
    assertThrows(
        IllegalArgumentException.class,
        () -> GcsCheckpointJob.validateTaskConfig("example-bucket", 0, 1, 0, 5, 6));
  }

  @Test
  void runTaskFailsAtStepOnAttemptZeroAndResumesOnRetry() {
    MemoryCheckpointStore store = new MemoryCheckpointStore();

    IllegalStateException err =
        assertThrows(
            IllegalStateException.class,
            () ->
                GcsCheckpointJob.runTask(
                    store,
                    "example-bucket",
                    "checkpoints/",
                    1,
                    2,
                    0,
                    5,
                    3,
                    new AtomicBoolean(false)));
    assertTrue(err.getMessage().contains("Simulated transient failure at step 3"));

    assertEquals(
        "{\"task_index\":1,\"task_attempt\":0,\"completed_step\":2,"
            + "\"total_steps\":5,\"status\":\"in_progress\"}",
        store.objects.get("checkpoints/task-1.json"));

    GcsCheckpointJob.Checkpoint resumed =
        GcsCheckpointJob.runTask(
            store,
            "example-bucket",
            "checkpoints/",
            1,
            2,
            1,
            5,
            3,
            new AtomicBoolean(false));

    assertEquals(new GcsCheckpointJob.Checkpoint(1, 1, 5, 5, "completed"), resumed);
    assertEquals(resumed.toJson(), store.objects.get("checkpoints/task-1.json"));
  }

  @Test
  void runTaskFlushesCheckpointOnSigterm() {
    MemoryCheckpointStore store = new MemoryCheckpointStore();
    store.save(
        "checkpoints/task-0.json", new GcsCheckpointJob.Checkpoint(0, 0, 2, 5, "in_progress"));

    IllegalStateException err =
        assertThrows(
            IllegalStateException.class,
            () ->
                GcsCheckpointJob.runTask(
                    store,
                    "example-bucket",
                    "checkpoints/",
                    0,
                    1,
                    0,
                    5,
                    null,
                    new AtomicBoolean(true)));
    assertTrue(err.getMessage().contains("SIGTERM"));

    assertEquals(
        "{\"task_index\":0,\"task_attempt\":0,\"completed_step\":2,"
            + "\"total_steps\":5,\"status\":\"interrupted\"}",
        store.objects.get("checkpoints/task-0.json"));
  }

  @Test
  void executeThrowsWhenCheckpointBucketMissing() {
    assertThrows(IllegalArgumentException.class, () -> GcsCheckpointJob.execute(Map.of()));
  }
}
