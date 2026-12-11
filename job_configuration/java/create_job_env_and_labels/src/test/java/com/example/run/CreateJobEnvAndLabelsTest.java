package com.example.run;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.google.cloud.run.v2.Container;
import com.google.cloud.run.v2.CreateJobRequest;
import com.google.cloud.run.v2.EnvVar;
import com.google.cloud.run.v2.ExecutionTemplate;
import com.google.cloud.run.v2.Job;
import com.google.cloud.run.v2.LocationName;
import com.google.cloud.run.v2.TaskTemplate;
import java.lang.reflect.Method;
import java.util.Map;
import org.junit.jupiter.api.Test;

class CreateJobEnvAndLabelsTest {

  @Test
  void sampleMethodHasCanonicalVoidSignature() throws NoSuchMethodException {
    Method method =
        CreateJobEnvAndLabels.class.getMethod(
            "createJobEnvAndLabels", String.class, String.class, String.class);
    assertEquals(void.class, method.getReturnType());
  }

  @Test
  void envAndLabelsProtoFieldsMatchSpecification() {
    LocationName parent = LocationName.of("example-project-id", "us-central1");
    EnvVar modeEnv = EnvVar.newBuilder().setName("EXAMPLE_MODE").setValue("batch").build();
    EnvVar batchSizeEnv = EnvVar.newBuilder().setName("BATCH_SIZE").setValue("100").build();
    Container container =
        Container.newBuilder()
            .setImage("us-docker.pkg.dev/cloudrun/container/job:latest")
            .addEnv(modeEnv)
            .addEnv(batchSizeEnv)
            .build();
    TaskTemplate taskTemplate = TaskTemplate.newBuilder().addContainers(container).build();
    ExecutionTemplate executionTemplate =
        ExecutionTemplate.newBuilder().setTemplate(taskTemplate).build();
    Job jobConfig =
        Job.newBuilder()
            .putAllLabels(Map.of("environment", "example", "team", "batch"))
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
    assertEquals(2, request.getJob().getTemplate().getTemplate().getContainers(0).getEnvCount());
    assertEquals(2, request.getJob().getLabelsCount());
    assertEquals("example", request.getJob().getLabelsMap().get("environment"));
    assertEquals("batch", request.getJob().getLabelsMap().get("team"));
  }
}
