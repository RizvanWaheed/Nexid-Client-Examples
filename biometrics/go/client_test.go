package nexid

import (
	"context"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestProblemDetailsBecomeAPIError(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Authorization") != "Bearer t" {
			t.Errorf("missing bearer token")
		}
		w.Header().Set("Content-Type", "application/problem+json")
		w.Header().Set("Retry-After", "7")
		w.WriteHeader(429)
		_, _ = w.Write([]byte(`{"status":429,"code":"rate.limited","title":"Too many","detail":"slow down","traceId":"abc"}`))
	}))
	defer srv.Close()
	_, err := New(srv.URL, StaticToken("t")).GetSubject(context.Background(), "x")
	var e *APIError
	if !errors.As(err, &e) || e.Code != "rate.limited" || e.RetryAfter.Seconds() != 7 || e.TraceID != "abc" {
		t.Fatalf("unexpected %#v", err)
	}
}

func TestMultipartFields(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if err := r.ParseMultipartForm(1 << 20); err != nil {
			t.Fatal(err)
		}
		if r.FormValue("position") != "LeftEye" || r.FormValue("maxCandidates") != "3" || len(r.MultipartForm.File["images"]) != 2 {
			t.Errorf("bad form %v", r.MultipartForm.Value)
		}
		if ct := r.MultipartForm.File["images"][0].Header.Get("Content-Type"); ct != "image/png" {
			t.Errorf("content type %s", ct)
		}
		if !strings.HasSuffix(r.URL.Path, "/v1/biometrics/iris/identifications") {
			t.Errorf("path %s", r.URL.Path)
		}
		_, _ = w.Write([]byte(`{"decision":"NoMatch","candidates":[],"gallerySize":0}`))
	}))
	defer srv.Close()
	res, err := New(srv.URL, nil).Modality(Iris).Identify(context.Background(), Capture{Position: "LeftEye",
		Images: []Image{{Data: []byte("a"), ContentType: "image/png"}, {Data: []byte("b"), ContentType: "image/png"}}}, 3)
	if err != nil || res.Decision != DecisionNoMatch {
		t.Fatal(err, res)
	}
}

func TestListAndUpdateSubjects(t *testing.T) {
	var gotQuery, gotBody, gotMethod string
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		gotMethod, gotQuery = r.Method, r.URL.RawQuery
		b, _ := io.ReadAll(r.Body)
		gotBody = string(b)
		w.Header().Set("Content-Type", "application/json")
		if r.Method == http.MethodGet {
			_, _ = w.Write([]byte(`{"items":[{"id":"s1","externalId":"E1","displayName":null,"userId":"u1","status":"Active"}],"total":1,"skip":0,"take":10}`))
			return
		}
		_, _ = w.Write([]byte(`{"id":"s1","externalId":"E1","displayName":"New","userId":null,"status":"Suspended"}`))
	}))
	defer srv.Close()
	c := New(srv.URL, nil)

	linked := true
	page, err := c.ListSubjects(context.Background(), SubjectQuery{Search: "Ali ce", LinkedToUser: &linked, Take: 10})
	if err != nil || page.Total != 1 || *page.Items[0].UserID != "u1" || page.Items[0].DisplayName != nil {
		t.Fatalf("list: %v %+v", err, page)
	}
	if gotQuery != "linkedToUser=true&search=Ali+ce&take=10" {
		t.Fatalf("query %q", gotQuery)
	}

	name, status := "New", "Suspended"
	s, err := c.UpdateSubject(context.Background(), "s1", SubjectUpdate{DisplayName: &name, Status: &status})
	if err != nil || gotMethod != http.MethodPatch || s.Status != "Suspended" {
		t.Fatalf("update: %v %s %+v", err, gotMethod, s)
	}
	if gotBody != `{"displayName":"New","status":"Suspended"}` {
		t.Fatalf("body %s", gotBody)
	}
	_, _ = c.UpdateSubject(context.Background(), "s1", SubjectUpdate{Status: &status})
	if gotBody != `{"status":"Suspended"}` {
		t.Fatalf("partial body %s", gotBody)
	}
}
