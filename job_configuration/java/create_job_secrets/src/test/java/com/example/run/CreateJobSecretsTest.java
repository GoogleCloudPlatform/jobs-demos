package com.example.run;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import com.google.cloud.run.v2.Container;
import com.google.cloud.run.v2.CreateJobRequest;
import com.google.cloud.run.v2.EnvVar;
import com.google.cloud.run.v2.EnvVarSource;
import com.google.cloud.run.v2.ExecutionTemplate;
import com.google.cloud.run.v2.Job;
import com.google.cloud.run.v2.LocationName;
import com.google.cloud.run.v2.SecretKeySelector;
import com.google.cloud.run.v2.TaskTemplate;
import java.lang.reflect.Method;
import org.junit.jupiter.api.Test;

class CreateJobSecretsTest {

  @Test
  void sampleMethodHasCanonicalVoidSignature() throws NoSuchMethodException {
    Method method =
        CreateJobSecrets.class.getMethod(
            "createJobSecrets",
            String.class,
            String.class,
            String.class,
            String.class,
            String.class);
    assertEquals(void.class, method.getReturnType());
  }

  @Test
  void secretEnvVarProtoFieldsMatchSpecification() {
    LocationName parent = LocationName.of("example-project-id", "us-central1");
    EnvVar secretEnv =
        EnvVar.newBuilder()
            .setName("EXAMPLE_SECRET")
            .setValueSource(
                EnvVarSource.newBuilder()
                    .setSecretKeyRef(
                        SecretKeySelector.newBuilder()
                            .setSecret("example-secret")
                            .setVersion("latest")
                            .build())
                    .build())
            .build();
    TaskTemplate taskTemplate =
        TaskTemplate.newBuilder()
            .addContainers(
                Container.newBuilder()
                    .setImage("us-docker.pkg.dev/cloudrun/container/job:latest")
                    .addEnv(secretEnv)
                    .build())
            .setServiceAccount("example-sa@example-project-id.iam.gserviceaccount.com")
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
    EnvVar configuredEnv = request.getJob().getTemplate().getTemplate().getContainers(0).getEnv(0);
    assertEquals("EXAMPLE_SECRET", configuredEnv.getName());
    assertEquals("example-secret", configuredEnv.getValueSource().getSecretKeyRef().getSecret());
    assertEquals("latest", configuredEnv.getValueSource().getSecretKeyRef().getVersion());
    assertNotNull(request.getJob().getTemplate().getTemplate().getServiceAccount());
  }

  @Test
  void entrypointResolvesArgsEnvAndFallback() {
    assertEquals("arg-proj", Entrypoint.resolveParam("env-proj", new String[] {"arg-proj"}, 0, "fb"));
    assertEquals("env-proj", Entrypoint.resolveParam("env-proj", new String[] {}, 0, "fb"));
    assertEquals("fb", Entrypoint.resolveParam("", new String[] {}, 0, "fb"));
  }
}
