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

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

final class GcsBatchJobTest {

  @Test
  void computeShardPartitionsEvenAndUnevenInputs() {
    assertEquals(List.of("a", "b"), GcsBatchJob.computeShard(List.of("a", "b", "c", "d"), 0, 2));
    assertEquals(List.of("c"), GcsBatchJob.computeShard(List.of("a", "b", "c"), 1, 2));
    assertEquals(List.of(), GcsBatchJob.computeShard(List.of(), 0, 2));
  }

  @Test
  void computeShardRejectsInvalidBounds() {
    assertThrows(
        IllegalArgumentException.class, () -> GcsBatchJob.computeShard(List.of("a"), 0, 0));
    assertThrows(
        IllegalArgumentException.class, () -> GcsBatchJob.computeShard(List.of("a"), 2, 2));
  }

  @Test
  void processShardComputesSha256AndSerializesJson() {
    GcsBatchJob.TaskSummary summary =
        GcsBatchJob.processShard(List.of("record-01", "record-02"), 1, 2);
    assertEquals(2, summary.linesProcessed());
    assertEquals(GcsBatchJob.sha256Hex("record-02"), summary.lastDigest());
    assertEquals(
        "{\"task_index\":1,\"task_count\":2,\"lines_processed\":2,\"last_digest\":\""
            + GcsBatchJob.sha256Hex("record-02")
            + "\"}",
        summary.toJson());
  }

  @Test
  void executeThrowsWhenInputBucketMissing() {
    assertThrows(IllegalArgumentException.class, () -> GcsBatchJob.execute(Map.of()));
  }
}
