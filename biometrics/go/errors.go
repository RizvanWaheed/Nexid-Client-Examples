package nexid

import (
	"fmt"
	"time"
)

// APIError is an RFC 9457 problem-details response. Code is stable and safe to branch on
// (e.g. subject.not_found, capture.quality_insufficient, enrollment.duplicate_identity).
type APIError struct {
	Status     int           `json:"status"`
	Code       string        `json:"code"`
	Title      string        `json:"title"`
	Detail     string        `json:"detail"`
	TraceID    string        `json:"traceId"`
	RetryAfter time.Duration `json:"-"` // set on 429 / 503 when the server sends Retry-After
}

func (e *APIError) Error() string {
	msg := e.Detail
	if msg == "" {
		msg = e.Title // Nexid puts the message in the title
	}
	return fmt.Sprintf("nexid: %d %s: %s (trace %s)", e.Status, e.Code, msg, e.TraceID)
}

// IsCaptureRejected reports a capture the subject should retake (quality, liveness, position, no face...).
func (e *APIError) IsCaptureRejected() bool { return e.Status == 422 }
