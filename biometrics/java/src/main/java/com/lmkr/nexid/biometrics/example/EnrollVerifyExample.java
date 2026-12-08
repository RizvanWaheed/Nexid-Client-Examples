package com.lmkr.nexid.biometrics.example;

import com.lmkr.nexid.biometrics.Capture;
import com.lmkr.nexid.biometrics.CaptureImage;
import com.lmkr.nexid.biometrics.ClientCredentialsTokenProvider;
import com.lmkr.nexid.biometrics.EnrollmentResult;
import com.lmkr.nexid.biometrics.IdentificationResult;
import com.lmkr.nexid.biometrics.Modality;
import com.lmkr.nexid.biometrics.ModalityClient;
import com.lmkr.nexid.biometrics.NexidApiException;
import com.lmkr.nexid.biometrics.NexidBiometricsClient;
import com.lmkr.nexid.biometrics.Subject;
import com.lmkr.nexid.biometrics.SubjectQuery;
import com.lmkr.nexid.biometrics.VerificationResult;
import java.nio.file.Path;
import java.util.List;
import java.util.UUID;

/**
 * Enroll, verify and identify a face.
 * NEXID_URL, NEXID_TOKEN_URL, NEXID_CLIENT_ID, NEXID_CLIENT_SECRET; argument: path to a JPEG.
 */
public final class EnrollVerifyExample {
    public static void main(String[] args) throws Exception {
        var tokens = new ClientCredentialsTokenProvider(System.getenv("NEXID_TOKEN_URL"), System.getenv("NEXID_CLIENT_ID"),
                System.getenv("NEXID_CLIENT_SECRET"), List.of("biometrics.enroll", "biometrics.verify", "biometrics.identify", "biometrics.admin"));
        var client = new NexidBiometricsClient(System.getenv("NEXID_URL"), tokens);
        ModalityClient face = client.modality(Modality.FACE);
        Capture capture = new Capture(List.of(CaptureImage.fromFile(Path.of(args[0]))), null, "Camera");

        Subject subject = client.createSubject("CNIC-" + UUID.randomUUID().toString().substring(0, 12), "Demo Subject");
        System.out.println("subject   " + subject.id() + " " + subject.externalId());
        try {
            EnrollmentResult enrolled = face.enroll(subject.id(), capture, null);
            System.out.println("enrolled  " + enrolled.templateId() + " quality " + enrolled.quality());
            VerificationResult verified = face.verify(subject.id(), capture);
            System.out.println("verified  " + verified.decision() + " score " + verified.score() + " threshold " + verified.threshold());
            IdentificationResult found = face.identify(capture, 5);
            System.out.println("identify  " + found.decision() + " candidates " + found.candidates().size() + " gallery " + found.gallerySize());
            System.out.println("templates " + client.subjectTemplates(subject.id()).templates().size());
            System.out.println("listed    " + client.listSubjects(SubjectQuery.search(subject.externalId(), 10)).total());
            System.out.println("renamed   " + client.updateSubject(subject.id(), "Demo Subject (renamed)", null).displayName());
        } catch (NexidApiException e) {
            if (e.isCaptureRejected()) {
                System.err.println("capture rejected (" + e.code() + "): " + e.detail() + ". Ask the subject to retake.");
                System.exit(2);
            }
            throw e;
        }
        try {
            client.findSubject("does-not-exist");
        } catch (NexidApiException e) {
            System.out.println("error     " + e.status() + " " + e.code());
        }
        client.deleteSubject(subject.id());
        System.out.println("deleted   " + subject.id());
    }
}
