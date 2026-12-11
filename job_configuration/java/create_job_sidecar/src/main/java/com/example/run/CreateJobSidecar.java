package com.example.run;

// [START cloudrun_v2_jobs_create_job_sidecar]
import com.google.api.gax.longrunning.OperationFuture;
import com.google.api.gax.rpc.AlreadyExistsException;
import com.google.api.gax.rpc.ApiException;
import com.google.cloud.run.v2.Container;
import com.google.cloud.run.v2.CreateJobRequest;
import com.google.cloud.run.v2.ExecutionTemplate;
import com.google.cloud.run.v2.Job;
import com.google.cloud.run.v2.JobsClient;
import com.google.cloud.run.v2.LocationName;
import com.google.cloud.run.v2.Probe;
import com.google.cloud.run.v2.TCPSocketAction;
import com.google.cloud.run.v2.TaskTemplate;
import com.google.protobuf.Timestamp;
import java.io.IOException;
import java.time.Instant;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.stream.Collectors;

public class CreateJobSidecar {

  /**
   * Creates a Cloud Run job with a primary container and a sidecar container.
   *
   * @param projectId Google Cloud project identifier (for example, "example-project-id").
   * @param locationId Cloud Run region identifier (for example, "us-central1").
   * @param jobId Identifier for the new job (for example, "example-job").
   */
  public static void createJobSidecar(String projectId, String locationId, String jobId) {
    LocationName parent = LocationName.of(projectId, locationId);
    // Wait for the sidecar container to start before running the primary container.
    Container primaryContainer =
        Container.newBuilder()
            .setName("app")
            .setImage("us-docker.pkg.dev/cloudrun/container/job:latest")
            .addDependsOn("sidecar")
            .build();
    Probe sidecarProbe =
        Probe.newBuilder()
            .setTcpSocket(TCPSocketAction.newBuilder().setPort(8080).build())
            .build();
    Container sidecarContainer =
        Container.newBuilder()
            .setName("sidecar")
            .setImage("us-docker.pkg.dev/cloudrun/container/job:latest")
            .setStartupProbe(sidecarProbe)
            .build();
    TaskTemplate taskTemplate =
        TaskTemplate.newBuilder()
            .addContainers(primaryContainer)
            .addContainers(sidecarContainer)
            .build();
    ExecutionTemplate executionTemplate =
        ExecutionTemplate.newBuilder().setTemplate(taskTemplate).build();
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
      List<Container> containers = response.getTemplate().getTemplate().getContainersList();
      String containerNames =
          containers.stream().map(Container::getName).collect(Collectors.joining(", "));
      System.out.printf("Resource ID: %s%n", response.getName());
      System.out.printf("Creation Date: %s%n", createdAt);
      System.out.printf("Container Count: %d%n", containers.size());
      System.out.printf("Containers: %s%n", containerNames);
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
// [END cloudrun_v2_jobs_create_job_sidecar]
