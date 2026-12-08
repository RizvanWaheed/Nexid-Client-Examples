// Enroll, verify and identify a face against the gateway (or clients/mock-server).
//
//	NEXID_URL=http://127.0.0.1:8080 NEXID_TOKEN_URL=http://127.0.0.1:8080/connect/token \
//	NEXID_CLIENT_ID=demo NEXID_CLIENT_SECRET=demo go run ./cmd/example face.jpg
package main

import (
	"context"
	"errors"
	"fmt"
	"log"
	"os"
	"time"

	nexid "github.com/lmkr/nexid-biometrics-go"
)

func main() {
	if len(os.Args) < 2 {
		log.Fatal("usage: example <face.jpg>")
	}
	img, err := os.ReadFile(os.Args[1])
	if err != nil {
		log.Fatal(err)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Minute)
	defer cancel()

	client := nexid.New(os.Getenv("NEXID_URL"), &nexid.ClientCredentials{
		TokenURL: os.Getenv("NEXID_TOKEN_URL"), ClientID: os.Getenv("NEXID_CLIENT_ID"), ClientSecret: os.Getenv("NEXID_CLIENT_SECRET"),
		Scopes: []string{"biometrics.enroll", "biometrics.verify", "biometrics.identify", "biometrics.admin"},
	})
	face := client.Modality(nexid.Face)
	capture := nexid.Capture{Images: []nexid.Image{{Data: img, ContentType: "image/jpeg"}}, Source: "Camera"}

	subject, err := client.CreateSubject(ctx, fmt.Sprintf("CNIC-%d", time.Now().UnixNano()), "Demo Subject")
	must(err)
	fmt.Println("subject  ", subject.ID, subject.ExternalID)

	enrolled, err := face.Enroll(ctx, subject.ID, capture, "")
	must(err)
	fmt.Printf("enrolled  template=%s quality=%.1f\n", enrolled.TemplateID, enrolled.Quality)

	verified, err := face.Verify(ctx, subject.ID, capture)
	must(err)
	fmt.Printf("verified  %s score=%.2f threshold=%.2f\n", verified.Decision, deref(verified.Score), verified.Threshold)

	found, err := face.Identify(ctx, capture, 5)
	must(err)
	fmt.Printf("identify  %s candidates=%d gallery=%d\n", found.Decision, len(found.Candidates), found.GallerySize)

	all, err := client.SubjectTemplates(ctx, subject.ID)
	must(err)
	fmt.Println("templates ", len(all.Templates), "unavailable:", all.UnavailableModalities)

	page, err := client.ListSubjects(ctx, nexid.SubjectQuery{Search: subject.ExternalID, Take: 10})
	must(err)
	fmt.Println("listed    ", page.Total)

	name := "Demo Subject (renamed)"
	renamed, err := client.UpdateSubject(ctx, subject.ID, nexid.SubjectUpdate{DisplayName: &name})
	must(err)
	fmt.Println("renamed   ", *renamed.DisplayName)

	_, err = client.FindSubject(ctx, "does-not-exist")
	var apiErr *nexid.APIError
	if errors.As(err, &apiErr) {
		fmt.Println("error     ", apiErr.Status, apiErr.Code)
	}

	must(client.DeleteSubject(ctx, subject.ID))
	fmt.Println("deleted   ", subject.ID)
}

func must(err error) {
	var apiErr *nexid.APIError
	if errors.As(err, &apiErr) && apiErr.IsCaptureRejected() {
		log.Fatalf("capture rejected (%s): %s, ask the subject to retake", apiErr.Code, apiErr.Detail)
	}
	if err != nil {
		log.Fatal(err)
	}
}

func deref(f *float64) float64 {
	if f == nil {
		return 0
	}
	return *f
}
