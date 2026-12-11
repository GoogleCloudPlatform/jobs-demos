package com.example.run;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.google.cloud.run.v2.Container;
import com.google.cloud.run.v2.CreateJobRequest;
import com.google.cloud.run.v2.ExecutionTemplate;
import com.google.cloud.run.v2.Job;
import com.google.cloud.run.v2.LocationName;
import com.google.cloud.run.v2.ResourceRequirements;
import com.google.cloud.run.v2.TaskTemplate;
import java.lang.reflect.Method;
import java.util.Map;
import org.junit.jupiter.api.Test;

class CreateJobResourceLimitsTest {

  @Test
  void sampleMethodHasCanonicalVoidSignature() throws NoSuchMethodException {
    Method method =
        CreateJobResourceLimits.class.getMethod(
            "createJobResourceLimits", String.class, String.class, String.class);
    assertEquals(void.class, method.getReturnType());
  }

  @Test
  void resourceLimitsProtoFieldsMatchSpecification() {
    LocationName parent = LocationName.of("example-project-id", "us-central1");
    ResourceRequirements resources =
        ResourceRequirements.newBuilder()
            .putLimits("cpu", "2")
            .putLimits("memory", "1Gi")
            .build();
    Container container =
        Container.newBuilder()
            .setImage("us-docker.pkg.dev/cloudrun/container/job:latest")
            .setResources(resources)
            .build();
    TaskTemplate taskTemplate = TaskTemplate.newBuilder().addContainers(container).build();
    ExecutionTemplate executionTemplate =
        ExecutionTemplate.newBuilder().setTemplate(taskTemplate).build();
    CreateJobRequest request =
        CreateJobRequest.newBuilder()
            .setParent(parent.toString())
            .setJobId("example-job")
            .setJob(Job.newBuilder().setTemplate(executionTemplate).build())
            .build();

    assertEquals("projects/example-project-id/locations/us-central1", request.getParent());
    assertEquals("example-job", request.getJobId());
    Map<String, String> limits =
        request.getJob().getTemplate().getTemplate().getContainers(0).getResources().getLimitsMap();
    assertEquals("2", limits.get("cpu"));
    assertEquals("1Gi", limits.get("memory"));
  }
}
