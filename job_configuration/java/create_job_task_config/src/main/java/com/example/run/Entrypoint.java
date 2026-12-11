package com.example.run;

public class Entrypoint {

  static String resolveParam(String envValue, String[] args, int index, String fallback) {
    String value = envValue;
    if (args.length > index && args[index] != null && !args[index].isEmpty()) {
      value = args[index];
    }
    if (value == null || value.isEmpty()) {
      return fallback;
    }
    return value;
  }

  public static void main(String[] args) {
    String projectId =
        resolveParam(System.getenv("GOOGLE_CLOUD_PROJECT"), args, 0, "example-project-id");
    String locationId = resolveParam(System.getenv("LOCATION_ID"), args, 1, "us-central1");
    String jobId = resolveParam(System.getenv("JOB_ID"), args, 2, "example-job");
    String serviceAccountEmail =
        resolveParam(
            System.getenv("SERVICE_ACCOUNT_EMAIL"),
            args,
            3,
            String.format("example-sa@%s.iam.gserviceaccount.com", projectId));

    CreateJobTaskConfig.createJobTaskConfig(projectId, locationId, jobId, serviceAccountEmail);
  }
}
