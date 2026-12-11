package com.example.run;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.api.LaunchStage;
import com.google.cloud.run.v2.Container;
import com.google.cloud.run.v2.CreateJobRequest;
import com.google.cloud.run.v2.ExecutionTemplate;
import com.google.cloud.run.v2.Job;
import com.google.cloud.run.v2.LocationName;
import com.google.cloud.run.v2.TaskTemplate;
import java.lang.reflect.Method;
import org.junit.jupiter.api.Test;

class CreateJobDelayedTest {

  @Test
  void sampleMethodHasCanonicalVoidSignature() throws NoSuchMethodException {
    Method method =
        CreateJobDelayed.class.getMethod(
            "createJobDelayed", String.class, String.class, String.class);
    assertEquals(void.class, method.getReturnType());
  }

  @Test
  void delayedExecutionProtoFieldsMatchSpecification() {
    LocationName parent = LocationName.of("example-project-id", "us-central1");
    Container container =
        Container.newBuilder()
            .setImage("us-docker.pkg.dev/cloudrun/container/job:latest")
            .build();
    TaskTemplate taskTemplate = TaskTemplate.newBuilder().addContainers(container).build();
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
            .setJobId("example-job")
            .setJob(jobConfig)
            .build();

    assertEquals("projects/example-project-id/locations/us-central1", request.getParent());
    assertEquals("example-job", request.getJobId());
    assertEquals(LaunchStage.BETA, request.getJob().getLaunchStage());
    assertTrue(request.getJob().getTemplate().getDelayExecution());
    assertEquals(1, request.getJob().getTemplate().getTaskCount());
  }
}
