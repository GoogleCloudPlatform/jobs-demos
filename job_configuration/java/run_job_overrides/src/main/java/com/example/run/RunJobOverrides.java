package com.example.run;

// [START cloudrun_v2_jobs_run_job_overrides]
import com.google.api.gax.longrunning.OperationFuture;
import com.google.api.gax.rpc.ApiException;
import com.google.api.gax.rpc.NotFoundException;
import com.google.cloud.run.v2.EnvVar;
import com.google.cloud.run.v2.Execution;
import com.google.cloud.run.v2.JobName;
import com.google.cloud.run.v2.JobsClient;
import com.google.cloud.run.v2.RunJobRequest;
import com.google.cloud.run.v2.RunJobRequest.Overrides;
import com.google.cloud.run.v2.RunJobRequest.Overrides.ContainerOverride;
import com.google.protobuf.Timestamp;
import java.io.IOException;
import java.time.Instant;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class RunJobOverrides {

  /**
   * Executes a Cloud Run job with per-execution task count, argument, and environment overrides.
   *
   * @param projectId Google Cloud project identifier (for example, "example-project-id").
   * @param locationId Cloud Run region identifier (for example, "us-central1").
   * @param jobId Identifier of the existing job (for example, "example-job").
   */
  public static void runJobOverrides(String projectId, String locationId, String jobId) {
    JobName name = JobName.of(projectId, locationId, jobId);
    EnvVar envOverride =
        EnvVar.newBuilder().setName("EXECUTION_MODE").setValue("override").build();
    ContainerOverride containerOverride =
        ContainerOverride.newBuilder()
            .addArgs("--mode=override")
            .addEnv(envOverride)
            .build();
    Overrides overrides =
        Overrides.newBuilder()
            .setTaskCount(2)
            .addContainerOverrides(containerOverride)
            .build();
    RunJobRequest request =
        RunJobRequest.newBuilder().setName(name.toString()).setOverrides(overrides).build();

    try (JobsClient client = JobsClient.create()) {
      OperationFuture<Execution, Execution> operation = client.runJobAsync(request);
      // Job execution runs asynchronously, so report the operation before waiting.
      System.out.printf("Operation: %s started; waiting for completion.%n", operation.getName());
      Execution response = operation.get(90, TimeUnit.SECONDS);

      Timestamp createTime = response.getCreateTime();
      Instant createdAt = Instant.ofEpochSecond(createTime.getSeconds(), createTime.getNanos());
      System.out.printf("Resource ID: %s%n", response.getName());
      System.out.printf("Creation Date: %s%n", createdAt);
      System.out.printf("Succeeded Count: %d%n", response.getSucceededCount());
      System.out.printf("Task Count: %d%n", response.getTaskCount());
      System.out.printf("Uid: %s%n", response.getUid());
    } catch (NotFoundException err) {
      System.err.printf(
          "error: job '%s' not found in location '%s' for project '%s': %s%n",
          jobId, locationId, projectId, err.getMessage());
    } catch (InterruptedException err) {
      Thread.currentThread().interrupt();
      System.err.printf(
          "error: interrupted while waiting for job '%s' in location '%s' for project '%s': %s%n",
          jobId, locationId, projectId, err.getMessage());
    } catch (ApiException | IOException | ExecutionException | TimeoutException err) {
      System.err.printf(
          "error: failed to run job '%s' in location '%s' for project '%s': %s%n",
          jobId, locationId, projectId, err.getMessage());
    }
  }
}
// [END cloudrun_v2_jobs_run_job_overrides]
