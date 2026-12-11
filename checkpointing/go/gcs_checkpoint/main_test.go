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

package main

import (
	"bytes"
	"context"
	"errors"
	"strings"
	"testing"
)

type memoryCheckpointStore struct {
	data    map[string]checkpoint
	loadErr error
}

func (m *memoryCheckpointStore) Load(_ context.Context, objectName string) (checkpoint, bool, error) {
	if m.loadErr != nil {
		return checkpoint{}, false, m.loadErr
	}
	cp, ok := m.data[objectName]
	return cp, ok, nil
}

func (m *memoryCheckpointStore) Save(_ context.Context, objectName string, cp checkpoint) error {
	m.data[objectName] = cp
	return nil
}

func TestValidateTaskConfig(t *testing.T) {
	tests := []struct {
		name    string
		cfg     taskConfig
		wantErr bool
	}{
		{
			name: "valid config",
			cfg: taskConfig{
				CheckpointBucket: "example-bucket",
				TaskIndex:        0,
				TaskCount:        2,
				TaskAttempt:      0,
				TotalSteps:       5,
				FailAtStep:       3,
			},
		},
		{
			name: "missing bucket",
			cfg: taskConfig{
				TaskCount:  1,
				TotalSteps: 5,
			},
			wantErr: true,
		},
		{
			name: "invalid taskCount",
			cfg: taskConfig{
				CheckpointBucket: "example-bucket",
				TaskCount:        0,
				TotalSteps:       5,
			},
			wantErr: true,
		},
		{
			name: "out of range taskIndex",
			cfg: taskConfig{
				CheckpointBucket: "example-bucket",
				TaskIndex:        2,
				TaskCount:        2,
				TotalSteps:       5,
			},
			wantErr: true,
		},
		{
			name: "negative taskAttempt",
			cfg: taskConfig{
				CheckpointBucket: "example-bucket",
				TaskCount:        1,
				TaskAttempt:      -1,
				TotalSteps:       5,
			},
			wantErr: true,
		},
		{
			name: "failAtStep exceeds totalSteps",
			cfg: taskConfig{
				CheckpointBucket: "example-bucket",
				TaskCount:        1,
				TotalSteps:       5,
				FailAtStep:       6,
			},
			wantErr: true,
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			err := validateTaskConfig(tc.cfg)
			if tc.wantErr && err == nil {
				t.Errorf("validateTaskConfig(%+v) error = nil, want non-nil error", tc.cfg)
			}
			if !tc.wantErr && err != nil {
				t.Errorf("validateTaskConfig(%+v) unexpected error = %v", tc.cfg, err)
			}
		})
	}
}

func TestRunTaskFailsAndResumesOnRetry(t *testing.T) {
	store := &memoryCheckpointStore{data: map[string]checkpoint{}}
	var buf bytes.Buffer

	attempt0 := taskConfig{
		CheckpointBucket: "example-bucket",
		CheckpointPrefix: "checkpoints/",
		TaskIndex:        1,
		TaskCount:        2,
		TaskAttempt:      0,
		TotalSteps:       5,
		FailAtStep:       3,
	}
	_, err := runTask(context.Background(), store, attempt0, &buf)
	if err == nil || !strings.Contains(err.Error(), "simulated transient failure at step 3") {
		t.Fatalf("runTask(attempt0) error = %v, want simulated transient failure at step 3", err)
	}

	saved := store.data["checkpoints/task-1.json"]
	wantBeforeRetry := checkpoint{
		TaskIndex:     1,
		TaskAttempt:   0,
		CompletedStep: 2,
		TotalSteps:    5,
		Status:        "in_progress",
	}
	if saved != wantBeforeRetry {
		t.Errorf("saved checkpoint before retry = %+v, want %+v", saved, wantBeforeRetry)
	}

	attempt1 := attempt0
	attempt1.TaskAttempt = 1
	got, err := runTask(context.Background(), store, attempt1, &buf)
	if err != nil {
		t.Fatalf("runTask(attempt1) unexpected error = %v", err)
	}

	wantAfterRetry := checkpoint{
		TaskIndex:     1,
		TaskAttempt:   1,
		CompletedStep: 5,
		TotalSteps:    5,
		Status:        "completed",
	}
	if got != wantAfterRetry {
		t.Errorf("runTask(attempt1) = %+v, want %+v", got, wantAfterRetry)
	}
	if store.data["checkpoints/task-1.json"] != wantAfterRetry {
		t.Errorf("stored checkpoint = %+v, want %+v", store.data["checkpoints/task-1.json"], wantAfterRetry)
	}
}

func TestRunTaskFlushesCheckpointOnCancellation(t *testing.T) {
	store := &memoryCheckpointStore{
		data: map[string]checkpoint{
			"checkpoints/task-0.json": {
				TaskIndex:     0,
				TaskAttempt:   0,
				CompletedStep: 2,
				TotalSteps:    5,
				Status:        "in_progress",
			},
		},
	}
	ctx, cancel := context.WithCancel(context.Background())
	cancel()

	var buf bytes.Buffer
	_, err := runTask(ctx, store, taskConfig{
		CheckpointBucket: "example-bucket",
		CheckpointPrefix: "checkpoints/",
		TaskIndex:        0,
		TaskCount:        1,
		TaskAttempt:      0,
		TotalSteps:       5,
	}, &buf)
	if !errors.Is(err, context.Canceled) {
		t.Fatalf("runTask(canceled) error = %v, want wrapped context.Canceled", err)
	}

	want := checkpoint{
		TaskIndex:     0,
		TaskAttempt:   0,
		CompletedStep: 2,
		TotalSteps:    5,
		Status:        "interrupted",
	}
	if got := store.data["checkpoints/task-0.json"]; got != want {
		t.Errorf("flushed checkpoint = %+v, want %+v", got, want)
	}
}

func TestRunRequiresCheckpointBucket(t *testing.T) {
	var buf bytes.Buffer
	err := run(context.Background(), func(string) string { return "" }, &buf)
	if err == nil || !strings.Contains(err.Error(), "CHECKPOINT_BUCKET") {
		t.Errorf("run() error = %v, want error containing %q", err, "CHECKPOINT_BUCKET")
	}
}
