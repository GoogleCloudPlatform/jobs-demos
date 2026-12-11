package com.example.run;

// [START cloudrun_v2_jobs_create_job_task_config]
import com.google.api.gax.longrunning.OperationFuture;
import com.google.api.gax.rpc.AlreadyExistsException;
import com.google.api.gax.rpc.ApiException;
import com.google.cloud.run.v2.Container;
import com.google.cloud.run.v2.CreateJobRequest;
import com.google.cloud.run.v2.ExecutionTemplate;
import com.google.cloud.run.v2.Job;
import com.google.cloud.run.v2.JobsClient;
import com.google.cloud.run.v2.LocationName;
import com.google.cloud.run.v2.TaskTemplate;
import com.google.protobuf.Duration;
import com.google.protobuf.Timestamp;
import java.io.IOException;
import java.time.Instant;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class CreateJobTaskConfig {

  /**
   * Creates a Cloud Run job with task count, parallelism, retry, and timeout settings.
   *
   * @param projectId Google Cloud project identifier (for example, "example-project-id").
   * @param locationId Cloud Run region identifier (for example, "us-central1").
   * @param jobId Identifier for the new job (for example, "example-job").
   * @param serviceAccountEmail Service account email for task execution (for example,
   *     "example-sa@example-project-id.iam.gserviceaccount.com").
   */
  public static void createJobTaskConfig(
      String projectId, String locationId, String jobId, String serviceAccountEmail) {
    LocationName parent = LocationName.of(projectId, locationId);
    Container container =
        Container.newBuilder()
            .setImage("us-docker.pkg.dev/cloudrun/container/job:latest")
            .build();
    // Limit each task attempt to 10 minutes (600 seconds).
    Duration taskTimeout = Duration.newBuilder().setSeconds(600).build();
    TaskTemplate taskTemplate =
        TaskTemplate.newBuilder()
            .addContainers(container)
            .setMaxRetries(3)
            .setTimeout(taskTimeout)
            .setServiceAccount(serviceAccountEmail)
            .build();
    ExecutionTemplate executionTemplate =
        ExecutionTemplate.newBuilder()
            .setTaskCount(2)
            .setParallelism(2)
            .setTemplate(taskTemplate)
            .build();
    Job jobConfig = Job.newBuilder().setTemplate(executionTemplate).build();
    CreateJobRequest request =
        CreateJobRequest.newBuilder()
            .setParent(parent.toString())
            .setJobId(jobId)
            .setJob(jobConfig)
            .build();

    try (JobsClient client = JobsClient.create()) {
      OperationFuture<Job, Job> operation = client.createJobAsync(request);
      // Job creation runs asynchronously, so report the operation before waiting.
      System.out.printf("Operation: %s started; waiting for completion.%n", operation.getName());
      Job response = operation.get(90, TimeUnit.SECONDS);

      Timestamp createTime = response.getCreateTime();
      Instant createdAt = Instant.ofEpochSecond(createTime.getSeconds(), createTime.getNanos());
      System.out.printf("Resource ID: %s%n", response.getName());
      System.out.printf("Creation Date: %s%n", createdAt);
      System.out.printf("Max Retries: %d%n", response.getTemplate().getTemplate().getMaxRetries());
      System.out.printf("Parallelism: %d%n", response.getTemplate().getParallelism());
      System.out.printf("Task Count: %d%n", response.getTemplate().getTaskCount());
      System.out.printf("Timeout: %ds%n", response.getTemplate().getTemplate().getTimeout().getSeconds());
    } catch (AlreadyExistsException err) {
      System.err.printf(
          "error: job '%s' already exists in location '%s' for project '%s': %s%n",
          jobId, locationId, projectId, err.getMessage());
    } catch (InterruptedException err) {
      Thread.currentThread().interrupt();
      System.err.printf(
          "error: interrupted while waiting for job '%s' in location '%s' for project '%s': %s%n",
          jobId, locationId, projectId, err.getMessage());
    } catch (ApiException | IOException | ExecutionException | TimeoutException err) {
      System.err.printf(
          "error: failed to create job '%s' in location '%s' for project '%s': %s%n",
          jobId, locationId, projectId, err.getMessage());
    }
  }
}
// [END cloudrun_v2_jobs_create_job_task_config]
