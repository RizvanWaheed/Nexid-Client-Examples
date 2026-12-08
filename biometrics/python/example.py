"""Enroll, verify and identify a face.

    NEXID_URL=http://127.0.0.1:8080 NEXID_TOKEN_URL=http://127.0.0.1:8080/connect/token \
    NEXID_CLIENT_ID=demo NEXID_CLIENT_SECRET=demo python example.py face.jpg
"""
import os
import sys
import uuid

from nexid_biometrics import (Capture, ClientCredentialsTokenProvider, Image, Modality, NexidApiError,
                              NexidBiometricsClient)

tokens = ClientCredentialsTokenProvider(os.environ["NEXID_TOKEN_URL"], os.environ["NEXID_CLIENT_ID"],
                                        os.environ["NEXID_CLIENT_SECRET"],
                                        ["biometrics.enroll", "biometrics.verify", "biometrics.identify", "biometrics.admin"])
client = NexidBiometricsClient(os.environ["NEXID_URL"], tokens)
face = client.modality(Modality.FACE)
capture = Capture([Image.from_file(sys.argv[1])], source="Camera")

subject = client.create_subject(f"CNIC-{uuid.uuid4().hex[:12]}", "Demo Subject")
print("subject  ", subject["id"], subject["externalId"])
try:
    enrolled = face.enroll(subject["id"], capture)
    print("enrolled  template=%s quality=%.1f" % (enrolled["templateId"], enrolled["quality"]))
    verified = face.verify(subject["id"], capture)
    print("verified ", verified["decision"], "score", verified["score"], "threshold", verified["threshold"])
    found = face.identify(capture, max_candidates=5)
    print("identify ", found["decision"], "candidates", len(found["candidates"]), "gallery", found["gallerySize"])
    print("templates", len(client.subject_templates(subject["id"])["templates"]))
    print("listed   ", client.list_subjects(search=subject["externalId"], take=10)["total"])
    print("renamed  ", client.update_subject(subject["id"], display_name="Demo Subject (renamed)")["displayName"])
except NexidApiError as e:
    if e.capture_rejected:
        sys.exit(f"capture rejected ({e.code}): {e.detail}. Ask the subject to retake.")
    raise
try:
    client.find_subject("does-not-exist")
except NexidApiError as e:
    print("error    ", e.status, e.code)
client.delete_subject(subject["id"])
print("deleted  ", subject["id"])
