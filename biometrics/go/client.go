// Package nexid is a client for the Nexid Biometrics API (through the gateway).
package nexid

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"mime/multipart"
	"net/http"
	"net/textproto"
	"net/url"
	"strconv"
	"strings"
	"time"
)

// Client calls the gateway. It is safe for concurrent use.
type Client struct {
	BaseURL    string // gateway root, e.g. http://localhost:8080
	Tokens     TokenSource
	HTTPClient *http.Client
}

// New creates a client with a 60 s timeout (matching can take several seconds for multi-frame captures).
func New(baseURL string, tokens TokenSource) *Client {
	return &Client{BaseURL: strings.TrimRight(baseURL, "/"), Tokens: tokens, HTTPClient: &http.Client{Timeout: 60 * time.Second}}
}

// ---------------------------------------------------------------- subjects

func (c *Client) CreateSubject(ctx context.Context, externalID, displayName string) (*Subject, error) {
	var s Subject
	return &s, c.doJSON(ctx, http.MethodPost, "/v1/biometrics/subjects", map[string]string{"externalId": externalID, "displayName": displayName}, &s)
}

func (c *Client) GetSubject(ctx context.Context, id string) (*Subject, error) {
	var s Subject
	return &s, c.doJSON(ctx, http.MethodGet, "/v1/biometrics/subjects/"+url.PathEscape(id), nil, &s)
}

func (c *Client) FindSubject(ctx context.Context, externalID string) (*Subject, error) {
	var s Subject
	return &s, c.doJSON(ctx, http.MethodGet, "/v1/biometrics/subjects/lookup?externalId="+url.QueryEscape(externalID), nil, &s)
}

// SetSubjectStatus sets Active or Suspended (scope biometrics.admin).
// ListSubjects pages through the organisation's subjects, newest first.
func (c *Client) ListSubjects(ctx context.Context, q SubjectQuery) (*SubjectPage, error) {
	v := url.Values{}
	if q.Search != "" {
		v.Set("search", q.Search)
	}
	if q.ExternalID != "" {
		v.Set("externalId", q.ExternalID)
	}
	if q.LinkedToUser != nil {
		v.Set("linkedToUser", strconv.FormatBool(*q.LinkedToUser))
	}
	if q.Skip > 0 {
		v.Set("skip", strconv.Itoa(q.Skip))
	}
	if q.Take > 0 {
		v.Set("take", strconv.Itoa(q.Take))
	}
	path := "/v1/biometrics/subjects"
	if len(v) > 0 {
		path += "?" + v.Encode()
	}
	var p SubjectPage
	return &p, c.doJSON(ctx, http.MethodGet, path, nil, &p)
}

// UpdateSubject renames, suspends or reactivates a subject (scope biometrics.admin).
func (c *Client) UpdateSubject(ctx context.Context, id string, u SubjectUpdate) (*Subject, error) {
	var s Subject
	return &s, c.doJSON(ctx, http.MethodPatch, "/v1/biometrics/subjects/"+url.PathEscape(id), u, &s)
}

func (c *Client) SetSubjectStatus(ctx context.Context, id, status string) (*Subject, error) {
	var s Subject
	return &s, c.doJSON(ctx, http.MethodPatch, "/v1/biometrics/subjects/"+url.PathEscape(id)+"/status", map[string]string{"status": status}, &s)
}

// DeleteSubject deletes the subject; every deployed modality erases its templates asynchronously (202).
func (c *Client) DeleteSubject(ctx context.Context, id string) error {
	return c.doJSON(ctx, http.MethodDelete, "/v1/biometrics/subjects/"+url.PathEscape(id), nil, nil)
}

// ---------------------------------------------------------------- gateway aggregation

func (c *Client) Modalities(ctx context.Context) ([]Capabilities, error) {
	var v []Capabilities
	return v, c.doJSON(ctx, http.MethodGet, "/v1/biometrics/modalities", nil, &v)
}

func (c *Client) SubjectTemplates(ctx context.Context, subjectID string) (*SubjectTemplates, error) {
	var v SubjectTemplates
	return &v, c.doJSON(ctx, http.MethodGet, "/v1/biometrics/subjects/"+url.PathEscape(subjectID)+"/templates", nil, &v)
}

// ---------------------------------------------------------------- one modality

// Modality returns the API of one modality service, e.g. c.Modality(nexid.Face).
func (c *Client) Modality(slug string) *ModalityClient {
	return &ModalityClient{c: c, prefix: "/v1/biometrics/" + slug}
}

type ModalityClient struct {
	c      *Client
	prefix string
}

func (m *ModalityClient) Capabilities(ctx context.Context) (*Capabilities, error) {
	var v Capabilities
	return &v, m.c.doJSON(ctx, http.MethodGet, m.prefix+"/capabilities", nil, &v)
}

// Enroll stores an encrypted template. externalID is only used by Standalone deployments to register the subject.
func (m *ModalityClient) Enroll(ctx context.Context, subjectID string, capture Capture, externalID string) (*EnrollmentResult, error) {
	var v EnrollmentResult
	extra := map[string]string{}
	if externalID != "" {
		extra["externalId"] = externalID
	}
	return &v, m.c.doMultipart(ctx, m.prefix+"/subjects/"+url.PathEscape(subjectID)+"/enrollments", capture, extra, &v)
}

// Verify is 1:1 matching. A NoMatch or Rejected decision is a normal result, not an error.
func (m *ModalityClient) Verify(ctx context.Context, subjectID string, capture Capture) (*VerificationResult, error) {
	var v VerificationResult
	return &v, m.c.doMultipart(ctx, m.prefix+"/subjects/"+url.PathEscape(subjectID)+"/verifications", capture, nil, &v)
}

// Identify is 1:N search. maxCandidates <= 0 uses the server default.
func (m *ModalityClient) Identify(ctx context.Context, capture Capture, maxCandidates int) (*IdentificationResult, error) {
	var v IdentificationResult
	extra := map[string]string{}
	if maxCandidates > 0 {
		extra["maxCandidates"] = strconv.Itoa(maxCandidates)
	}
	return &v, m.c.doMultipart(ctx, m.prefix+"/identifications", capture, extra, &v)
}

func (m *ModalityClient) Templates(ctx context.Context, subjectID string) ([]TemplateSummary, error) {
	var v []TemplateSummary
	return v, m.c.doJSON(ctx, http.MethodGet, m.prefix+"/subjects/"+url.PathEscape(subjectID)+"/templates", nil, &v)
}

func (m *ModalityClient) DeleteTemplate(ctx context.Context, subjectID, templateID string) error {
	return m.c.doJSON(ctx, http.MethodDelete, m.prefix+"/subjects/"+url.PathEscape(subjectID)+"/templates/"+url.PathEscape(templateID), nil, nil)
}

// EraseSubject removes all the subject's templates in this modality (Standalone erasure path).
func (m *ModalityClient) EraseSubject(ctx context.Context, subjectID string) error {
	return m.c.doJSON(ctx, http.MethodDelete, m.prefix+"/subjects/"+url.PathEscape(subjectID), nil, nil)
}

// ---------------------------------------------------------------- transport

func (c *Client) doJSON(ctx context.Context, method, path string, in, out any) error {
	var body io.Reader
	if in != nil {
		b, err := json.Marshal(in)
		if err != nil {
			return err
		}
		body = bytes.NewReader(b)
	}
	return c.do(ctx, method, path, body, "application/json", out)
}

func (c *Client) doMultipart(ctx context.Context, path string, capture Capture, extra map[string]string, out any) error {
	if len(capture.Images) == 0 {
		return fmt.Errorf("nexid: capture needs at least one image")
	}
	var buf bytes.Buffer
	w := multipart.NewWriter(&buf)
	if capture.Position != "" {
		_ = w.WriteField("position", capture.Position)
	}
	if capture.Source != "" {
		_ = w.WriteField("source", capture.Source)
	}
	for k, v := range extra {
		_ = w.WriteField(k, v)
	}
	for i, img := range capture.Images {
		name := img.FileName
		if name == "" {
			name = fmt.Sprintf("frame-%d", i)
		}
		ct := img.ContentType
		if ct == "" {
			ct = http.DetectContentType(img.Data)
		}
		h := make(textproto.MIMEHeader)
		h.Set("Content-Disposition", fmt.Sprintf(`form-data; name="images"; filename=%q`, name))
		h.Set("Content-Type", ct)
		part, err := w.CreatePart(h)
		if err != nil {
			return err
		}
		if _, err := part.Write(img.Data); err != nil {
			return err
		}
	}
	if err := w.Close(); err != nil {
		return err
	}
	return c.do(ctx, http.MethodPost, path, &buf, w.FormDataContentType(), out)
}

func (c *Client) do(ctx context.Context, method, path string, body io.Reader, contentType string, out any) error {
	req, err := http.NewRequestWithContext(ctx, method, c.BaseURL+path, body)
	if err != nil {
		return err
	}
	if body != nil {
		req.Header.Set("Content-Type", contentType)
	}
	req.Header.Set("Accept", "application/json")
	if c.Tokens != nil {
		tok, err := c.Tokens.Token(ctx)
		if err != nil {
			return fmt.Errorf("nexid: token: %w", err)
		}
		req.Header.Set("Authorization", "Bearer "+tok)
	}
	resp, err := c.HTTPClient.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	data, err := io.ReadAll(io.LimitReader(resp.Body, 8<<20))
	if err != nil {
		return err
	}
	if resp.StatusCode >= 400 {
		apiErr := &APIError{Status: resp.StatusCode, Title: http.StatusText(resp.StatusCode)}
		_ = json.Unmarshal(data, apiErr)
		if apiErr.Code == "" {
			apiErr.Code = fmt.Sprintf("http.%d", resp.StatusCode)
		}
		if s, err := strconv.Atoi(resp.Header.Get("Retry-After")); err == nil {
			apiErr.RetryAfter = time.Duration(s) * time.Second
		}
		return apiErr
	}
	if out == nil || len(data) == 0 {
		return nil
	}
	return json.Unmarshal(data, out)
}
