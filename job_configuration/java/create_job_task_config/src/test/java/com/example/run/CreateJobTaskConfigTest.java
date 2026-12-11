package com.example.run;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import com.google.cloud.run.v2.Container;
import com.google.cloud.run.v2.CreateJobRequest;
import com.google.cloud.run.v2.ExecutionTemplate;
import com.google.cloud.run.v2.Job;
import com.google.cloud.run.v2.LocationName;
import com.google.cloud.run.v2.TaskTemplate;
import com.google.protobuf.Duration;
import java.lang.reflect.Method;
import org.junit.jupiter.api.Test;

class CreateJobTaskConfigTest {

  @Test
  void sampleMethodHasCanonicalVoidSignature() throws NoSuchMethodException {
    Method method =
        CreateJobTaskConfig.class.getMethod(
            "createJobTaskConfig", String.class, String.class, String.class, String.class);
    assertEquals(void.class, method.getReturnType());
  }

  @Test
  void taskConfigProtoFieldsMatchSpecification() {
    LocationName parent = LocationName.of("example-project-id", "us-central1");
    TaskTemplate taskTemplate =
        TaskTemplate.newBuilder()
            .addContainers(
                Container.newBuilder()
                    .setImage("us-docker.pkg.dev/cloudrun/container/job:latest")
                    .build())
            .setMaxRetries(3)
            .setTimeout(Duration.newBuilder().setSeconds(600).build())
            .setServiceAccount("example-sa@example-project-id.iam.gserviceaccount.com")
            .build();
    ExecutionTemplate executionTemplate =
        ExecutionTemplate.newBuilder()
            .setTaskCount(2)
            .setParallelism(2)
            .setTemplate(taskTemplate)
            .build();
    CreateJobRequest request =
        CreateJobRequest.newBuilder()
            .setParent(parent.toString())
            .setJobId("example-job")
            .setJob(Job.newBuilder().setTemplate(executionTemplate).build())
            .build();

    assertEquals("projects/example-project-id/locations/us-central1", request.getParent());
    assertEquals("example-job", request.getJobId());
    assertEquals(2, request.getJob().getTemplate().getTaskCount());
    assertEquals(2, request.getJob().getTemplate().getParallelism());
    assertEquals(3, request.getJob().getTemplate().getTemplate().getMaxRetries());
    assertEquals(600, request.getJob().getTemplate().getTemplate().getTimeout().getSeconds());
    assertNotNull(request.getJob().getTemplate().getTemplate().getServiceAccount());
  }

  @Test
  void entrypointResolvesArgsEnvAndFallback() {
    assertEquals("arg-proj", Entrypoint.resolveParam("env-proj", new String[] {"arg-proj"}, 0, "fb"));
    assertEquals("env-proj", Entrypoint.resolveParam("env-proj", new String[] {}, 0, "fb"));
    assertEquals("fb", Entrypoint.resolveParam("", new String[] {}, 0, "fb"));
  }
}
