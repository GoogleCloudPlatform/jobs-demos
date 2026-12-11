package com.example.run;

// [START cloudrun_v2_jobs_schedule_job]
import com.google.api.gax.rpc.AlreadyExistsException;
import com.google.api.gax.rpc.ApiException;
import com.google.cloud.scheduler.v1.CloudSchedulerClient;
import com.google.cloud.scheduler.v1.CreateJobRequest;
import com.google.cloud.scheduler.v1.HttpMethod;
import com.google.cloud.scheduler.v1.HttpTarget;
import com.google.cloud.scheduler.v1.Job;
import com.google.cloud.scheduler.v1.JobName;
import com.google.cloud.scheduler.v1.LocationName;
import com.google.cloud.scheduler.v1.OAuthToken;
import java.io.IOException;

public class ScheduleJob {

  /**
   * Creates a Cloud Scheduler job that triggers a Cloud Run job on a cron schedule.
   *
   * @param projectId Google Cloud project identifier (for example, "example-project-id").
   * @param schedulerLocation Cloud Scheduler region identifier (for example, "us-central1").
   * @param schedulerJobId Identifier for the new Cloud Scheduler job (for example,
   *     "example-scheduler-job").
   * @param cloudRunLocation Cloud Run region identifier (for example, "us-central1").
   * @param runJobId Identifier of the target Cloud Run job (for example, "example-run-job").
   * @param serviceAccountEmail Invoker service account email granted roles/run.invoker (for
   *     example, "example-invoker@example-project-id.iam.gserviceaccount.com").
   */
  public static void scheduleJob(
      String projectId,
      String schedulerLocation,
      String schedulerJobId,
      String cloudRunLocation,
      String runJobId,
      String serviceAccountEmail) {
    LocationName parent = LocationName.of(projectId, schedulerLocation);
    JobName jobName = JobName.of(projectId, schedulerLocation, schedulerJobId);
    String runUri =
        String.format(
            "https://run.googleapis.com/v2/projects/%s/locations/%s/jobs/%s:run",
            projectId, cloudRunLocation, runJobId);

    // Use OAuth token authentication because the target is a Google API (*.googleapis.com).
    OAuthToken oauthToken =
        OAuthToken.newBuilder()
            .setServiceAccountEmail(serviceAccountEmail)
            .setScope("https://www.googleapis.com/auth/cloud-platform")
            .build();
    HttpTarget httpTarget =
        HttpTarget.newBuilder()
            .setUri(runUri)
            .setHttpMethod(HttpMethod.POST)
            .setOauthToken(oauthToken)
            .build();
    Job jobConfig =
        Job.newBuilder()
            .setName(jobName.toString())
            .setHttpTarget(httpTarget)
            .setSchedule("0 9 * * *")
            .setTimeZone("UTC")
            .build();
    CreateJobRequest request =
        CreateJobRequest.newBuilder().setParent(parent.toString()).setJob(jobConfig).build();

    try (CloudSchedulerClient client = CloudSchedulerClient.create()) {
      Job response = client.createJob(request);
      System.out.printf("Resource ID: %s%n", response.getName());
      System.out.printf("Schedule: %s%n", response.getSchedule());
      System.out.printf("State: %s%n", response.getState());
      System.out.printf("Time Zone: %s%n", response.getTimeZone());
    } catch (AlreadyExistsException err) {
      System.err.printf(
          "error: scheduler job '%s' already exists in location '%s' for project '%s': %s%n",
          schedulerJobId, schedulerLocation, projectId, err.getMessage());
    } catch (ApiException | IOException err) {
      System.err.printf(
          "error: failed to create scheduler job '%s' in location '%s' for project '%s': %s%n",
          schedulerJobId, schedulerLocation, projectId, err.getMessage());
    }
  }
}
// [END cloudrun_v2_jobs_schedule_job]
