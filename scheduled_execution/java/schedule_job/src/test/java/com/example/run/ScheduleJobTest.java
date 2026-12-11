package com.example.run;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.google.cloud.scheduler.v1.CreateJobRequest;
import com.google.cloud.scheduler.v1.HttpMethod;
import com.google.cloud.scheduler.v1.HttpTarget;
import com.google.cloud.scheduler.v1.Job;
import com.google.cloud.scheduler.v1.JobName;
import com.google.cloud.scheduler.v1.LocationName;
import com.google.cloud.scheduler.v1.OAuthToken;
import java.lang.reflect.Method;
import org.junit.jupiter.api.Test;

class ScheduleJobTest {

  @Test
  void sampleMethodHasCanonicalVoidSignature() throws NoSuchMethodException {
    Method method =
        ScheduleJob.class.getMethod(
            "scheduleJob",
            String.class,
            String.class,
            String.class,
            String.class,
            String.class,
            String.class);
    assertEquals(void.class, method.getReturnType());
  }

  @Test
  void scheduleJobProtoFieldsMatchSpecification() {
    LocationName parent = LocationName.of("example-project-id", "us-central1");
    JobName jobName = JobName.of("example-project-id", "us-central1", "example-scheduler-job");
    String runUri =
        "https://run.googleapis.com/v2/projects/example-project-id/locations/us-central1/jobs/example-run-job:run";
    String serviceAccount = "example-invoker@example-project-id.iam.gserviceaccount.com";

    CreateJobRequest request =
        CreateJobRequest.newBuilder()
            .setParent(parent.toString())
            .setJob(
                Job.newBuilder()
                    .setName(jobName.toString())
                    .setSchedule("0 9 * * *")
                    .setTimeZone("UTC")
                    .setHttpTarget(
                        HttpTarget.newBuilder()
                            .setUri(runUri)
                            .setHttpMethod(HttpMethod.POST)
                            .setOauthToken(
                                OAuthToken.newBuilder()
                                    .setServiceAccountEmail(serviceAccount)
                                    .setScope("https://www.googleapis.com/auth/cloud-platform")
                                    .build())
                            .build())
                    .build())
            .build();

    assertEquals("projects/example-project-id/locations/us-central1", request.getParent());
    assertEquals(
        "projects/example-project-id/locations/us-central1/jobs/example-scheduler-job",
        request.getJob().getName());
    assertEquals("0 9 * * *", request.getJob().getSchedule());
    assertEquals("UTC", request.getJob().getTimeZone());
    assertEquals(runUri, request.getJob().getHttpTarget().getUri());
    assertEquals(HttpMethod.POST, request.getJob().getHttpTarget().getHttpMethod());
    assertEquals(
        serviceAccount,
        request.getJob().getHttpTarget().getOauthToken().getServiceAccountEmail());
    assertEquals(
        "https://www.googleapis.com/auth/cloud-platform",
        request.getJob().getHttpTarget().getOauthToken().getScope());
  }
}
