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
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"slices"
	"strings"
	"testing"

	"cloud.google.com/go/storage"
)

func TestComputeShard(t *testing.T) {
	tests := []struct {
		name      string
		lines     []string
		taskIndex int
		taskCount int
		want      []string
		wantErr   bool
	}{
		{
			name:      "even split first shard",
			lines:     []string{"a", "b", "c", "d"},
			taskIndex: 0,
			taskCount: 2,
			want:      []string{"a", "b"},
		},
		{
			name:      "uneven split trailing shard",
			lines:     []string{"a", "b", "c"},
			taskIndex: 1,
			taskCount: 2,
			want:      []string{"c"},
		},
		{
			name:      "empty input",
			lines:     nil,
			taskIndex: 0,
			taskCount: 2,
			want:      nil,
		},
		{
			name:      "invalid taskCount",
			lines:     []string{"a"},
			taskIndex: 0,
			taskCount: 0,
			wantErr:   true,
		},
		{
			name:      "out of range taskIndex",
			lines:     []string{"a"},
			taskIndex: 2,
			taskCount: 2,
			wantErr:   true,
		},
	}

	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			got, err := computeShard(tc.lines, tc.taskIndex, tc.taskCount)
			if tc.wantErr {
				if err == nil {
					t.Errorf("computeShard(%v, %d, %d) error = nil, want non-nil error", tc.lines, tc.taskIndex, tc.taskCount)
				}
				return
			}
			if err != nil {
				t.Fatalf("computeShard(%v, %d, %d) unexpected error: %v", tc.lines, tc.taskIndex, tc.taskCount, err)
			}
			if !slices.Equal(got, tc.want) {
				t.Errorf("computeShard(%v, %d, %d) = %v, want %v", tc.lines, tc.taskIndex, tc.taskCount, got, tc.want)
			}
		})
	}
}

func TestProcessLines(t *testing.T) {
	lines := []string{"record-01", "record-02"}
	gotCount, gotDigest := processLines(lines)
	sum := sha256.Sum256([]byte("record-02"))
	wantDigest := hex.EncodeToString(sum[:])

	if gotCount != 2 {
		t.Errorf("processLines(%v) count = %d, want 2", lines, gotCount)
	}
	if gotDigest != wantDigest {
		t.Errorf("processLines(%v) digest = %q, want %q", lines, gotDigest, wantDigest)
	}
}

func TestFormatStorageError(t *testing.T) {
	err := formatStorageError("example-bucket", "missing.txt", storage.ErrObjectNotExist)
	if !errors.Is(err, storage.ErrObjectNotExist) {
		t.Errorf("formatStorageError() = %v, want wrapped storage.ErrObjectNotExist", err)
	}
	if !strings.Contains(err.Error(), "missing.txt") || !strings.Contains(err.Error(), "example-bucket") {
		t.Errorf("formatStorageError() = %q, want bucket and object context", err.Error())
	}
}

func TestRunRequiresInputBucket(t *testing.T) {
	var buf bytes.Buffer
	err := run(context.Background(), func(string) string { return "" }, &buf)
	if err == nil || !strings.Contains(err.Error(), "INPUT_BUCKET") {
		t.Errorf("run() error = %v, want error containing %q", err, "INPUT_BUCKET")
	}
}
