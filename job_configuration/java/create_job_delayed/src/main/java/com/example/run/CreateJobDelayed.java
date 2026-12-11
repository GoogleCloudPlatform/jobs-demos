package com.example.run;

// [START cloudrun_v2_jobs_create_job_delayed]
import com.google.api.LaunchStage;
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
import com.google.protobuf.Timestamp;
import java.io.IOException;
import java.time.Instant;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class CreateJobDelayed {

  /**
   * Creates a Cloud Run job configured for delayed execution.
   *
   * @param projectId Google Cloud project identifier (for example, "example-project-id").
   * @param locationId Cloud Run region identifier (for example, "us-central1").
   * @param jobId Identifier for the new job (for example, "example-job").
   */
  public static void createJobDelayed(String projectId, String locationId, String jobId) {
    LocationName parent = LocationName.of(projectId, locationId);
    Container container =
        Container.newBuilder()
            .setImage("us-docker.pkg.dev/cloudrun/container/job:latest")
            .build();
    TaskTemplate taskTemplate = TaskTemplate.newBuilder().addContainers(container).build();
    // Delayed execution schedules tasks within 12 hours based on capacity and
    // requires the BETA launch stage.
    ExecutionTemplate executionTemplate =
        ExecutionTemplate.newBuilder()
            .setDelayExecution(true)
            .setTaskCount(1)
            .setTemplate(taskTemplate)
            .build();
    Job jobConfig =
        Job.newBuilder()
            .setLaunchStage(LaunchStage.BETA)
            .setTemplate(executionTemplate)
            .build();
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
      System.out.printf("Delay Execution: %b%n", response.getTemplate().getDelayExecution());
      System.out.printf("Task Count: %d%n", response.getTemplate().getTaskCount());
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
// [END cloudrun_v2_jobs_create_job_delayed]
