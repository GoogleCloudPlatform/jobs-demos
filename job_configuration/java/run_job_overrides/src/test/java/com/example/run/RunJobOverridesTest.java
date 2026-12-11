package com.example.run;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.google.cloud.run.v2.EnvVar;
import com.google.cloud.run.v2.JobName;
import com.google.cloud.run.v2.RunJobRequest;
import com.google.cloud.run.v2.RunJobRequest.Overrides;
import com.google.cloud.run.v2.RunJobRequest.Overrides.ContainerOverride;
import java.lang.reflect.Method;
import org.junit.jupiter.api.Test;

class RunJobOverridesTest {

  @Test
  void sampleMethodHasCanonicalVoidSignature() throws NoSuchMethodException {
    Method method =
        RunJobOverrides.class.getMethod(
            "runJobOverrides", String.class, String.class, String.class);
    assertEquals(void.class, method.getReturnType());
  }

  @Test
  void overridesProtoFieldsMatchSpecification() {
    JobName name = JobName.of("example-project-id", "us-central1", "example-job");
    ContainerOverride containerOverride =
        ContainerOverride.newBuilder()
            .addArgs("--mode=override")
            .addEnv(EnvVar.newBuilder().setName("EXECUTION_MODE").setValue("override").build())
            .build();
    RunJobRequest request =
        RunJobRequest.newBuilder()
            .setName(name.toString())
            .setOverrides(
                Overrides.newBuilder()
                    .setTaskCount(2)
                    .addContainerOverrides(containerOverride)
                    .build())
            .build();

    assertEquals(
        "projects/example-project-id/locations/us-central1/jobs/example-job", request.getName());
    assertEquals(2, request.getOverrides().getTaskCount());
    assertEquals("--mode=override", request.getOverrides().getContainerOverrides(0).getArgs(0));
    assertEquals(
        "EXECUTION_MODE", request.getOverrides().getContainerOverrides(0).getEnv(0).getName());
    assertEquals(
        "override", request.getOverrides().getContainerOverrides(0).getEnv(0).getValue());
  }

  @Test
  void entrypointResolvesArgsEnvAndFallback() {
    assertEquals("arg-job", Entrypoint.resolveParam("env-job", new String[] {"p", "l", "arg-job"}, 2, "fb"));
    assertEquals("env-job", Entrypoint.resolveParam("env-job", new String[] {}, 2, "fb"));
    assertEquals("fb", Entrypoint.resolveParam(null, new String[] {}, 2, "fb"));
  }
}
