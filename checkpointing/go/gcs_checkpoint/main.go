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

// Command gcs_checkpoint persists per-step Cloud Run job progress to Cloud
// Storage, handles SIGTERM gracefully, and resumes across retries.
package main

// [START cloudrun_jobs_checkpointing_gcs_checkpoint]
import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/signal"
	"strconv"
	"strings"
	"syscall"
	"time"

	"cloud.google.com/go/storage"
)

type checkpoint struct {
	TaskIndex     int    `json:"task_index"`
	TaskAttempt   int    `json:"task_attempt"`
	CompletedStep int    `json:"completed_step"`
	TotalSteps    int    `json:"total_steps"`
	Status        string `json:"status"`
}

type taskConfig struct {
	CheckpointBucket string
	CheckpointPrefix string
	TaskIndex        int
	TaskCount        int
	TaskAttempt      int
	TotalSteps       int
	FailAtStep       int // 0 means disabled
}

type checkpointStore interface {
	Load(ctx context.Context, objectName string) (checkpoint, bool, error)
	Save(ctx context.Context, objectName string, cp checkpoint) error
}

type gcsCheckpointStore struct {
	bucketName string
	bucket     *storage.BucketHandle
}

func (s *gcsCheckpointStore) Load(ctx context.Context, objectName string) (checkpoint, bool, error) {
	reader, err := s.bucket.Object(objectName).NewReader(ctx)
	if err != nil {
		if errors.Is(err, storage.ErrObjectNotExist) {
			return checkpoint{}, false, nil
		}
		return checkpoint{}, false, fmt.Errorf("read gs://%s/%s: %w", s.bucketName, objectName, err)
	}
	raw, readErr := io.ReadAll(reader)
	closeErr := reader.Close()
	if readErr != nil {
		return checkpoint{}, false, fmt.Errorf("read gs://%s/%s: %w", s.bucketName, objectName, readErr)
	}
	if closeErr != nil {
		return checkpoint{}, false, fmt.Errorf("close gs://%s/%s: %w", s.bucketName, objectName, closeErr)
	}

	var cp checkpoint
	if err := json.Unmarshal(raw, &cp); err != nil {
		return checkpoint{}, false, fmt.Errorf("parse checkpoint gs://%s/%s: %w", s.bucketName, objectName, err)
	}
	return cp, true, nil
}

func (s *gcsCheckpointStore) Save(ctx context.Context, objectName string, cp checkpoint) error {
	payload, err := json.Marshal(cp)
	if err != nil {
		return fmt.Errorf("marshal checkpoint: %w", err)
	}
	writer := s.bucket.Object(objectName).NewWriter(ctx)
	writer.ContentType = "application/json"
	if _, err := writer.Write(payload); err != nil {
		_ = writer.Close()
		return fmt.Errorf("write gs://%s/%s: %w", s.bucketName, objectName, err)
	}
	if err := writer.Close(); err != nil {
		return fmt.Errorf("close gs://%s/%s: %w", s.bucketName, objectName, err)
	}
	return nil
}

func validateTaskConfig(cfg taskConfig) error {
	if cfg.CheckpointBucket == "" {
		return errors.New("CHECKPOINT_BUCKET environment variable is required")
	}
	if cfg.TaskCount < 1 {
		return fmt.Errorf("taskCount must be >= 1, got %d", cfg.TaskCount)
	}
	if cfg.TaskIndex < 0 || cfg.TaskIndex >= cfg.TaskCount {
		return fmt.Errorf("taskIndex must be in [0, %d), got %d", cfg.TaskCount, cfg.TaskIndex)
	}
	if cfg.TaskAttempt < 0 {
		return fmt.Errorf("taskAttempt must be >= 0, got %d", cfg.TaskAttempt)
	}
	if cfg.TotalSteps < 1 {
		return fmt.Errorf("totalSteps must be >= 1, got %d", cfg.TotalSteps)
	}
	if cfg.FailAtStep < 0 || cfg.FailAtStep > cfg.TotalSteps {
		return fmt.Errorf("failAtStep must be in [1, %d], got %d", cfg.TotalSteps, cfg.FailAtStep)
	}
	return nil
}

func runTask(ctx context.Context, store checkpointStore, cfg taskConfig, out io.Writer) (checkpoint, error) {
	if err := validateTaskConfig(cfg); err != nil {
		return checkpoint{}, err
	}

	objectName := fmt.Sprintf("%stask-%d.json", cfg.CheckpointPrefix, cfg.TaskIndex)
	existing, found, err := store.Load(ctx, objectName)
	if err != nil {
		return checkpoint{}, err
	}

	completedStep := 0
	if found {
		completedStep = existing.CompletedStep
	}

	if completedStep >= cfg.TotalSteps {
		cp := checkpoint{
			TaskIndex:     cfg.TaskIndex,
			TaskAttempt:   cfg.TaskAttempt,
			CompletedStep: completedStep,
			TotalSteps:    cfg.TotalSteps,
			Status:        "completed",
		}
		fmt.Fprintf(out, "Task %d/%d (attempt %d): already completed (%d/%d) at gs://%s/%s\n",
			cfg.TaskIndex, cfg.TaskCount, cfg.TaskAttempt, completedStep, cfg.TotalSteps,
			cfg.CheckpointBucket, objectName)
		return cp, nil
	}

	fmt.Fprintf(out, "Task %d/%d (attempt %d): resuming from step %d/%d\n",
		cfg.TaskIndex, cfg.TaskCount, cfg.TaskAttempt, completedStep, cfg.TotalSteps)

	var last checkpoint
	for step := completedStep + 1; step <= cfg.TotalSteps; step++ {
		if ctx.Err() != nil {
			interrupted := checkpoint{
				TaskIndex:     cfg.TaskIndex,
				TaskAttempt:   cfg.TaskAttempt,
				CompletedStep: completedStep,
				TotalSteps:    cfg.TotalSteps,
				Status:        "interrupted",
			}
			flushCtx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
			saveErr := store.Save(flushCtx, objectName, interrupted)
			cancel()
			if saveErr != nil {
				return interrupted, fmt.Errorf("task %d interrupted after step %d; flush checkpoint failed: %w",
					cfg.TaskIndex, completedStep, saveErr)
			}
			return interrupted, fmt.Errorf("task %d interrupted by SIGTERM after step %d: %w",
				cfg.TaskIndex, completedStep, ctx.Err())
		}

		if cfg.FailAtStep > 0 && step == cfg.FailAtStep && cfg.TaskAttempt == 0 {
			return checkpoint{}, fmt.Errorf(
				"simulated transient failure at step %d on attempt %d (checkpoint saved at step %d)",
				step, cfg.TaskAttempt, completedStep)
		}

		completedStep = step
		status := "in_progress"
		if completedStep == cfg.TotalSteps {
			status = "completed"
		}
		last = checkpoint{
			TaskIndex:     cfg.TaskIndex,
			TaskAttempt:   cfg.TaskAttempt,
			CompletedStep: completedStep,
			TotalSteps:    cfg.TotalSteps,
			Status:        status,
		}
		if err := store.Save(ctx, objectName, last); err != nil {
			return checkpoint{}, err
		}
		fmt.Fprintf(out, "Task %d/%d (attempt %d): saved step %d/%d (%s) to gs://%s/%s\n",
			cfg.TaskIndex, cfg.TaskCount, cfg.TaskAttempt, completedStep, cfg.TotalSteps,
			status, cfg.CheckpointBucket, objectName)
	}

	return last, nil
}

func parseEnvInt(raw string, fallback int) (int, error) {
	if strings.TrimSpace(raw) == "" {
		return fallback, nil
	}
	return strconv.Atoi(strings.TrimSpace(raw))
}

func run(ctx context.Context, env func(string) string, out io.Writer) error {
	checkpointBucket := strings.TrimSpace(env("CHECKPOINT_BUCKET"))
	if checkpointBucket == "" {
		return errors.New("CHECKPOINT_BUCKET environment variable is required")
	}

	checkpointPrefix := env("CHECKPOINT_PREFIX")
	if checkpointPrefix == "" {
		checkpointPrefix = "checkpoints/"
	}

	totalSteps, err := parseEnvInt(env("TOTAL_STEPS"), 5)
	if err != nil {
		return fmt.Errorf("parse TOTAL_STEPS: %w", err)
	}
	failAtStep, err := parseEnvInt(env("FAIL_AT_STEP"), 0)
	if err != nil {
		return fmt.Errorf("parse FAIL_AT_STEP: %w", err)
	}
	if strings.TrimSpace(env("FAIL_AT_STEP")) != "" && failAtStep < 1 {
		return fmt.Errorf("FAIL_AT_STEP must be >= 1, got %d", failAtStep)
	}
	taskIndex, err := parseEnvInt(env("CLOUD_RUN_TASK_INDEX"), 0)
	if err != nil {
		return fmt.Errorf("parse CLOUD_RUN_TASK_INDEX: %w", err)
	}
	taskCount, err := parseEnvInt(env("CLOUD_RUN_TASK_COUNT"), 1)
	if err != nil {
		return fmt.Errorf("parse CLOUD_RUN_TASK_COUNT: %w", err)
	}
	taskAttempt, err := parseEnvInt(env("CLOUD_RUN_TASK_ATTEMPT"), 0)
	if err != nil {
		return fmt.Errorf("parse CLOUD_RUN_TASK_ATTEMPT: %w", err)
	}

	client, err := storage.NewClient(ctx)
	if err != nil {
		return fmt.Errorf("create storage client: %w", err)
	}
	defer client.Close()

	store := &gcsCheckpointStore{
		bucketName: checkpointBucket,
		bucket:     client.Bucket(checkpointBucket),
	}
	cfg := taskConfig{
		CheckpointBucket: checkpointBucket,
		CheckpointPrefix: checkpointPrefix,
		TaskIndex:        taskIndex,
		TaskCount:        taskCount,
		TaskAttempt:      taskAttempt,
		TotalSteps:       totalSteps,
		FailAtStep:       failAtStep,
	}
	_, err = runTask(ctx, store, cfg, out)
	return err
}

// [END cloudrun_jobs_checkpointing_gcs_checkpoint]

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM)
	defer stop()

	if err := run(ctx, os.Getenv, os.Stdout); err != nil {
		fmt.Fprintf(os.Stderr, "error: %v\n", err)
		os.Exit(1)
	}
}
