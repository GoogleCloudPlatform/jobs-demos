package com.example.run;

// [START cloudrun_v2_jobs_create_job_gcs_volume]
import com.google.api.gax.longrunning.OperationFuture;
import com.google.api.gax.rpc.AlreadyExistsException;
import com.google.api.gax.rpc.ApiException;
import com.google.cloud.run.v2.Container;
import com.google.cloud.run.v2.CreateJobRequest;
import com.google.cloud.run.v2.ExecutionTemplate;
import com.google.cloud.run.v2.GCSVolumeSource;
import com.google.cloud.run.v2.Job;
import com.google.cloud.run.v2.JobsClient;
import com.google.cloud.run.v2.LocationName;
import com.google.cloud.run.v2.TaskTemplate;
import com.google.cloud.run.v2.Volume;
import com.google.cloud.run.v2.VolumeMount;
import com.google.protobuf.Timestamp;
import java.io.IOException;
import java.time.Instant;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class CreateJobGcsVolume {

  /**
   * Creates a Cloud Run job with a Cloud Storage FUSE volume mount.
   *
   * @param projectId Google Cloud project identifier (for example, "example-project-id").
   * @param locationId Cloud Run region identifier (for example, "us-central1").
   * @param jobId Identifier for the new job (for example, "example-job").
   * @param bucketName Cloud Storage bucket name (for example, "example-bucket").
   * @param serviceAccountEmail Service account email for task execution (for example,
   *     "example-sa@example-project-id.iam.gserviceaccount.com").
   */
  public static void createJobGcsVolume(
      String projectId,
      String locationId,
      String jobId,
      String bucketName,
      String serviceAccountEmail) {
    LocationName parent = LocationName.of(projectId, locationId);
    VolumeMount volumeMount =
        VolumeMount.newBuilder().setName("gcs-vol").setMountPath("/mnt/gcs").build();
    Container container =
        Container.newBuilder()
            .setImage("us-docker.pkg.dev/cloudrun/container/job:latest")
            .addVolumeMounts(volumeMount)
            .build();
    Volume volume =
        Volume.newBuilder()
            .setName("gcs-vol")
            .setGcs(
                GCSVolumeSource.newBuilder()
                    .setBucket(bucketName)
                    .setReadOnly(false)
                    .build())
            .build();
    TaskTemplate taskTemplate =
        TaskTemplate.newBuilder()
            .addContainers(container)
            .addVolumes(volume)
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
      String volumeName =
          response.getTemplate().getTemplate().getVolumesCount() > 0
              ? response.getTemplate().getTemplate().getVolumes(0).getName()
              : "";
      String mountPath =
          response.getTemplate().getTemplate().getContainersCount() > 0
                  && response.getTemplate().getTemplate().getContainers(0).getVolumeMountsCount()
                      > 0
              ? response
                  .getTemplate()
                  .getTemplate()
                  .getContainers(0)
                  .getVolumeMounts(0)
                  .getMountPath()
              : "";
      System.out.printf("Resource ID: %s%n", response.getName());
      System.out.printf("Creation Date: %s%n", createdAt);
      System.out.printf("Mount Path: %s%n", mountPath);
      System.out.printf("Volume Name: %s%n", volumeName);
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
// [END cloudrun_v2_jobs_create_job_gcs_volume]
