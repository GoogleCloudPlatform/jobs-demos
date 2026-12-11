package com.example.run;

// [START cloudrun_v2_jobs_create_job_secrets]
import com.google.api.gax.longrunning.OperationFuture;
import com.google.api.gax.rpc.AlreadyExistsException;
import com.google.api.gax.rpc.ApiException;
import com.google.cloud.run.v2.Container;
import com.google.cloud.run.v2.CreateJobRequest;
import com.google.cloud.run.v2.EnvVar;
import com.google.cloud.run.v2.EnvVarSource;
import com.google.cloud.run.v2.ExecutionTemplate;
import com.google.cloud.run.v2.Job;
import com.google.cloud.run.v2.JobsClient;
import com.google.cloud.run.v2.LocationName;
import com.google.cloud.run.v2.SecretKeySelector;
import com.google.cloud.run.v2.TaskTemplate;
import com.google.protobuf.Timestamp;
import java.io.IOException;
import java.time.Instant;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class CreateJobSecrets {

  /**
   * Creates a Cloud Run job with a Secret Manager secret exposed as an environment variable.
   *
   * @param projectId Google Cloud project identifier (for example, "example-project-id").
   * @param locationId Cloud Run region identifier (for example, "us-central1").
   * @param jobId Identifier for the new job (for example, "example-job").
   * @param secretId Secret Manager secret identifier (for example, "example-secret").
   * @param serviceAccountEmail Service account email for task execution (for example,
   *     "example-sa@example-project-id.iam.gserviceaccount.com").
   */
  public static void createJobSecrets(
      String projectId,
      String locationId,
      String jobId,
      String secretId,
      String serviceAccountEmail) {
    LocationName parent = LocationName.of(projectId, locationId);
    EnvVar secretEnv =
        EnvVar.newBuilder()
            .setName("EXAMPLE_SECRET")
            .setValueSource(
                EnvVarSource.newBuilder()
                    .setSecretKeyRef(
                        SecretKeySelector.newBuilder()
                            .setSecret(secretId)
                            .setVersion("latest")
                            .build())
                    .build())
            .build();
    Container container =
        Container.newBuilder()
            .setImage("us-docker.pkg.dev/cloudrun/container/job:latest")
            .addEnv(secretEnv)
            .build();
    TaskTemplate taskTemplate =
        TaskTemplate.newBuilder()
            .addContainers(container)
            .setServiceAccount(serviceAccountEmail)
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
      // Log only the secret resource identifier, never the secret payload.
      String secretName =
          response.getTemplate().getTemplate().getContainersCount() > 0
                  && response.getTemplate().getTemplate().getContainers(0).getEnvCount() > 0
              ? response
                  .getTemplate()
                  .getTemplate()
                  .getContainers(0)
                  .getEnv(0)
                  .getValueSource()
                  .getSecretKeyRef()
                  .getSecret()
              : "";
      System.out.printf("Resource ID: %s%n", response.getName());
      System.out.printf("Creation Date: %s%n", createdAt);
      System.out.printf("Secret Name: %s%n", secretName);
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
// [END cloudrun_v2_jobs_create_job_secrets]
