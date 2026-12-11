// Copyright 2026 Google LLC
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//      http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

// Command gcs_batch shards and processes a Cloud Storage text file across
// parallel Cloud Run job tasks.
package main

// [START cloudrun_jobs_parallel_processing_gcs_batch]
import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"os"
	"strconv"
	"strings"

	"cloud.google.com/go/storage"
	"google.golang.org/api/option"
)

type taskResult struct {
	TaskIndex      int    `json:"task_index"`
	TaskCount      int    `json:"task_count"`
	LinesProcessed int    `json:"lines_processed"`
	LastDigest     string `json:"last_digest"`
}

func computeShard(lines []string, taskIndex, taskCount int) ([]string, error) {
	if taskCount < 1 {
		return nil, fmt.Errorf("taskCount must be >= 1, got %d", taskCount)
	}
	if taskIndex < 0 || taskIndex >= taskCount {
		return nil, fmt.Errorf("taskIndex must be in [0, %d), got %d", taskCount, taskIndex)
	}
	if len(lines) == 0 {
		return nil, nil
	}
	chunkSize := int(math.Ceil(float64(len(lines)) / float64(taskCount)))
	start := chunkSize * taskIndex
	if start >= len(lines) {
		return nil, nil
	}
	end := min(start+chunkSize, len(lines))
	return lines[start:end], nil
}

func processLines(lines []string) (int, string) {
	var lastDigest string
	for _, line := range lines {
		sum := sha256.Sum256([]byte(line))
		lastDigest = hex.EncodeToString(sum[:])
	}
	return len(lines), lastDigest
}

func splitNonEmptyLines(raw string) []string {
	var lines []string
	for _, line := range strings.Split(strings.ReplaceAll(raw, "\r\n", "\n"), "\n") {
		if line != "" {
			lines = append(lines, line)
		}
	}
	return lines
}

func newStorageClient(ctx context.Context, apiEndpoint string) (*storage.Client, error) {
	var opts []option.ClientOption
	if apiEndpoint != "" {
		opts = append(opts, option.WithEndpoint(apiEndpoint))
	}
	return storage.NewClient(ctx, opts...)
}

func formatStorageError(bucket, object string, err error) error {
	if errors.Is(err, storage.ErrObjectNotExist) {
		return fmt.Errorf("object %q not found in bucket %q: %w", object, bucket, err)
	}
	if errors.Is(err, storage.ErrBucketNotExist) {
		return fmt.Errorf("bucket %q not found: %w", bucket, err)
	}
	return fmt.Errorf("access gs://%s/%s: %w", bucket, object, err)
}

func run(ctx context.Context, env func(string) string, out io.Writer) error {
	inputBucket := strings.TrimSpace(env("INPUT_BUCKET"))
	if inputBucket == "" {
		return errors.New("INPUT_BUCKET environment variable is required")
	}

	inputFile := env("INPUT_FILE")
	if inputFile == "" {
		inputFile = "input_file.txt"
	}
	outputPrefix := env("OUTPUT_PREFIX")
	if outputPrefix == "" {
		outputPrefix = "results/"
	}

	taskIndex, err := parseEnvInt(env("CLOUD_RUN_TASK_INDEX"), 0)
	if err != nil {
		return fmt.Errorf("parse CLOUD_RUN_TASK_INDEX: %w", err)
	}
	taskCount, err := parseEnvInt(env("CLOUD_RUN_TASK_COUNT"), 1)
	if err != nil {
		return fmt.Errorf("parse CLOUD_RUN_TASK_COUNT: %w", err)
	}

	client, err := newStorageClient(ctx, strings.TrimSpace(env("STORAGE_API_ENDPOINT")))
	if err != nil {
		return fmt.Errorf("create storage client: %w", err)
	}
	defer client.Close()

	bucket := client.Bucket(inputBucket)
	reader, err := bucket.Object(inputFile).NewReader(ctx)
	if err != nil {
		return formatStorageError(inputBucket, inputFile, err)
	}
	rawBytes, readErr := io.ReadAll(reader)
	closeErr := reader.Close()
	if readErr != nil {
		return fmt.Errorf("read gs://%s/%s: %w", inputBucket, inputFile, readErr)
	}
	if closeErr != nil {
		return fmt.Errorf("close reader for gs://%s/%s: %w", inputBucket, inputFile, closeErr)
	}

	shard, err := computeShard(splitNonEmptyLines(string(rawBytes)), taskIndex, taskCount)
	if err != nil {
		return err
	}
	count, lastDigest := processLines(shard)

	result := taskResult{
		TaskIndex:      taskIndex,
		TaskCount:      taskCount,
		LinesProcessed: count,
		LastDigest:     lastDigest,
	}
	payload, err := json.Marshal(result)
	if err != nil {
		return fmt.Errorf("marshal task result: %w", err)
	}

	outputName := fmt.Sprintf("%stask-%d.json", outputPrefix, taskIndex)
	writer := bucket.Object(outputName).NewWriter(ctx)
	writer.ContentType = "application/json"
	if _, err := writer.Write(payload); err != nil {
		_ = writer.Close()
		return fmt.Errorf("write gs://%s/%s: %w", inputBucket, outputName, err)
	}
	if err := writer.Close(); err != nil {
		return fmt.Errorf("close gs://%s/%s: %w", inputBucket, outputName, err)
	}

	fmt.Fprintf(out, "Task %d/%d: processed %d line(s) from gs://%s/%s -> gs://%s/%s\n",
		taskIndex, taskCount, count, inputBucket, inputFile, inputBucket, outputName)
	return nil
}

func parseEnvInt(raw string, fallback int) (int, error) {
	if strings.TrimSpace(raw) == "" {
		return fallback, nil
	}
	return strconv.Atoi(strings.TrimSpace(raw))
}

// [END cloudrun_jobs_parallel_processing_gcs_batch]

func main() {
	if err := run(context.Background(), os.Getenv, os.Stdout); err != nil {
		fmt.Fprintf(os.Stderr, "error: %v\n", err)
		os.Exit(1)
	}
}
