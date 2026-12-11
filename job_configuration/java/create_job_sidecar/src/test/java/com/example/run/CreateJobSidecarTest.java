package com.example.run;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.google.cloud.run.v2.Container;
import com.google.cloud.run.v2.CreateJobRequest;
import com.google.cloud.run.v2.ExecutionTemplate;
import com.google.cloud.run.v2.Job;
import com.google.cloud.run.v2.LocationName;
import com.google.cloud.run.v2.TaskTemplate;
import java.lang.reflect.Method;
import java.util.List;
import org.junit.jupiter.api.Test;

class CreateJobSidecarTest {

  @Test
  void sampleMethodHasCanonicalVoidSignature() throws NoSuchMethodException {
    Method method =
        CreateJobSidecar.class.getMethod(
            "createJobSidecar", String.class, String.class, String.class);
    assertEquals(void.class, method.getReturnType());
  }

  @Test
  void sidecarProtoFieldsMatchSpecification() {
    LocationName parent = LocationName.of("example-project-id", "us-central1");
    Container primaryContainer =
        Container.newBuilder()
            .setName("app")
            .setImage("us-docker.pkg.dev/cloudrun/container/job:latest")
            .addDependsOn("sidecar")
            .build();
    Container sidecarContainer =
        Container.newBuilder()
            .setName("sidecar")
            .setImage("us-docker.pkg.dev/cloudrun/container/job:latest")
            .build();
    TaskTemplate taskTemplate =
        TaskTemplate.newBuilder()
            .addContainers(primaryContainer)
            .addContainers(sidecarContainer)
            .build();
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
    List<Container> containers =
        request.getJob().getTemplate().getTemplate().getContainersList();
    assertEquals(2, containers.size());
    assertEquals("app", containers.get(0).getName());
    assertEquals(List.of("sidecar"), containers.get(0).getDependsOnList());
    assertEquals("sidecar", containers.get(1).getName());
  }

  @Test
  void entrypointResolvesArgsEnvAndFallback() {
    assertEquals("arg-proj", Entrypoint.resolveParam("env-proj", new String[] {"arg-proj"}, 0, "fb"));
    assertEquals("env-proj", Entrypoint.resolveParam("env-proj", new String[] {}, 0, "fb"));
    assertEquals("fb", Entrypoint.resolveParam("", new String[] {}, 0, "fb"));
  }
}
