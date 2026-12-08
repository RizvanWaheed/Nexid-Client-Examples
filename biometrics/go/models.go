package nexid

import "time"

// Modality slugs as used in gateway routes (/v1/biometrics/{slug}/...).
const (
	Face         = "face"
	Fingerprint  = "fingerprint"
	PalmPrint    = "palm-print"
	Iris         = "iris"
	Retina       = "retina"
	FingerVein   = "finger-vein"
	PalmVein     = "palm-vein"
	HandGeometry = "hand-geometry"
	Ear          = "ear"
	Gait         = "gait"
)

// Decision values returned by verification and identification.
const (
	DecisionMatch    = "Match"
	DecisionNoMatch  = "NoMatch"
	DecisionRejected = "Rejected"
)

type Subject struct {
	ID          string    `json:"id"`
	ExternalID  string    `json:"externalId"`
	DisplayName *string   `json:"displayName"`
	UserID      *string   `json:"userId"` // linked Nexid user (biometric sign-in), nil for a standalone subject
	Status      string    `json:"status"` // Active | Suspended
	CreatedAt   time.Time `json:"createdAt"`
	UpdatedAt   time.Time `json:"updatedAt"`
}

// SubjectQuery filters ListSubjects (newest first). Search matches the exact external id or the start of the
// display name; Take is 1-200 (0 means the server default, 50).
type SubjectQuery struct {
	Search       string
	ExternalID   string
	LinkedToUser *bool
	Skip, Take   int
}

type SubjectPage struct {
	Items []Subject `json:"items"`
	Total int       `json:"total"`
	Skip  int       `json:"skip"`
	Take  int       `json:"take"`
}

// SubjectUpdate changes only the fields that are set.
type SubjectUpdate struct {
	DisplayName *string `json:"displayName,omitempty"`
	Status      *string `json:"status,omitempty"` // Active | Suspended
}

// Image is one captured frame. ContentType must be image/jpeg, image/png, image/bmp or image/webp (max 10 MB).
type Image struct {
	Data        []byte
	ContentType string
	FileName    string
}

// Capture is the multipart payload for enroll, verify and identify.
type Capture struct {
	Images   []Image
	Position string // e.g. RightIndex, LeftEye, RightHand; empty = Unspecified (face, gait)
	Source   string // Camera | Scanner | Upload | Video; empty = Upload
}

type Capabilities struct {
	Modality                      string   `json:"modality"`
	Category                      string   `json:"category"`
	Slug                          string   `json:"slug"`
	Enabled                       bool     `json:"enabled"`
	Available                     bool     `json:"available"`
	Algorithm                     *string  `json:"algorithm"`
	Threshold                     *float64 `json:"threshold"`
	MinFrames                     int      `json:"minFrames"`
	MaxFrames                     int      `json:"maxFrames"`
	LivenessAvailable             bool     `json:"livenessAvailable"`
	LivenessRequiredForEnrollment bool     `json:"livenessRequiredForEnrollment"`
	LivenessRequiredForMatching   bool     `json:"livenessRequiredForMatching"`
	RequiresPosition              bool     `json:"requiresPosition"`
	AllowedPositions              []string `json:"allowedPositions"`
	MinQuality                    float64  `json:"minQuality"`
	MinWidth                      int      `json:"minWidth"`
	MinHeight                     int      `json:"minHeight"`
}

type EnrollmentResult struct {
	TemplateID          string   `json:"templateId"`
	Modality            string   `json:"modality"`
	Position            string   `json:"position"`
	Algorithm           string   `json:"algorithm"`
	Quality             float64  `json:"quality"`
	Liveness            *float64 `json:"liveness"`
	ReplacedTemplateIDs []string `json:"replacedTemplateIds"`
}

type VerificationResult struct {
	Decision   string   `json:"decision"`
	Modality   string   `json:"modality"`
	Score      *float64 `json:"score"`
	Threshold  float64  `json:"threshold"`
	Quality    float64  `json:"quality"`
	Liveness   *float64 `json:"liveness"`
	ReasonCode *string  `json:"reasonCode"`
	Reason     *string  `json:"reason"`
}

type Candidate struct {
	SubjectID  string  `json:"subjectId"`
	ExternalID string  `json:"externalId"`
	UserID     *string `json:"userId"`
	Score      float64 `json:"score"`
	Position   string  `json:"position"`
}

type IdentificationResult struct {
	Decision    string      `json:"decision"`
	Modality    string      `json:"modality"`
	Threshold   float64     `json:"threshold"`
	Quality     float64     `json:"quality"`
	Liveness    *float64    `json:"liveness"`
	Candidates  []Candidate `json:"candidates"`
	GallerySize int         `json:"gallerySize"`
	ReasonCode  *string     `json:"reasonCode"`
	Reason      *string     `json:"reason"`
}

type TemplateSummary struct {
	ID           string    `json:"id"`
	SubjectID    string    `json:"subjectId"`
	Modality     string    `json:"modality"`
	Position     string    `json:"position"`
	Source       string    `json:"source"`
	Algorithm    string    `json:"algorithm"`
	QualityScore float64   `json:"qualityScore"`
	CreatedAt    time.Time `json:"createdAt"`
}

type SubjectTemplates struct {
	SubjectID             string            `json:"subjectId"`
	Templates             []TemplateSummary `json:"templates"`
	UnavailableModalities []string          `json:"unavailableModalities"`
}
