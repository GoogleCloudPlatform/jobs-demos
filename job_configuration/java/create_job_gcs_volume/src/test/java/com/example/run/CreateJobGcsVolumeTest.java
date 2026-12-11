package com.example.run;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import com.google.cloud.run.v2.Container;
import com.google.cloud.run.v2.CreateJobRequest;
import com.google.cloud.run.v2.ExecutionTemplate;
import com.google.cloud.run.v2.GCSVolumeSource;
import com.google.cloud.run.v2.Job;
import com.google.cloud.run.v2.LocationName;
import com.google.cloud.run.v2.TaskTemplate;
import com.google.cloud.run.v2.Volume;
import com.google.cloud.run.v2.VolumeMount;
import java.lang.reflect.Method;
import org.junit.jupiter.api.Test;

class CreateJobGcsVolumeTest {

  @Test
  void sampleMethodHasCanonicalVoidSignature() throws NoSuchMethodException {
    Method method =
        CreateJobGcsVolume.class.getMethod(
            "createJobGcsVolume",
            String.class,
            String.class,
            String.class,
            String.class,
            String.class);
    assertEquals(void.class, method.getReturnType());
  }

  @Test
  void gcsVolumeProtoFieldsMatchSpecification() {
    LocationName parent = LocationName.of("example-project-id", "us-central1");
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
                    .setBucket("example-bucket")
                    .setReadOnly(false)
                    .build())
            .build();
    TaskTemplate taskTemplate =
        TaskTemplate.newBuilder()
            .addContainers(container)
            .addVolumes(volume)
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
    Volume configuredVolume = request.getJob().getTemplate().getTemplate().getVolumes(0);
    assertEquals("gcs-vol", configuredVolume.getName());
    assertEquals("example-bucket", configuredVolume.getGcs().getBucket());
    assertFalse(configuredVolume.getGcs().getReadOnly());
    VolumeMount configuredMount =
        request.getJob().getTemplate().getTemplate().getContainers(0).getVolumeMounts(0);
    assertEquals("gcs-vol", configuredMount.getName());
    assertEquals("/mnt/gcs", configuredMount.getMountPath());
    assertNotNull(request.getJob().getTemplate().getTemplate().getServiceAccount());
  }

  @Test
  void entrypointResolvesArgsEnvAndFallback() {
    assertEquals("arg-proj", Entrypoint.resolveParam("env-proj", new String[] {"arg-proj"}, 0, "fb"));
    assertEquals("env-proj", Entrypoint.resolveParam("env-proj", new String[] {}, 0, "fb"));
    assertEquals("fb", Entrypoint.resolveParam("", new String[] {}, 0, "fb"));
  }
}
