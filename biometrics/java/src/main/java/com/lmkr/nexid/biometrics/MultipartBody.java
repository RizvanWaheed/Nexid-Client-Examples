package com.lmkr.nexid.biometrics;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

/** Builds multipart/form-data with text fields and the "images" file parts. */
final class MultipartBody {
    private final String boundary = "nexid-" + UUID.randomUUID();
    private final ByteArrayOutputStream out = new ByteArrayOutputStream();

    static MultipartBody of(Capture capture, Map<String, String> fields) {
        MultipartBody body = new MultipartBody();
        body.field("position", capture.position());
        body.field("source", capture.source());
        fields.forEach(body::field);
        int i = 0;
        for (CaptureImage image : capture.images()) {
            String name = image.fileName() == null ? "frame-" + i : image.fileName();
            body.write("--" + body.boundary + "\r\nContent-Disposition: form-data; name=\"images\"; filename=\""
                    + name.replace("\"", "") + "\"\r\nContent-Type: " + image.contentType() + "\r\n\r\n");
            body.out.writeBytes(image.data());
            body.write("\r\n");
            i++;
        }
        body.write("--" + body.boundary + "--\r\n");
        return body;
    }

    String contentType() {
        return "multipart/form-data; boundary=" + boundary;
    }

    byte[] bytes() {
        return out.toByteArray();
    }

    private void field(String name, String value) {
        if (value != null) {
            write("--" + boundary + "\r\nContent-Disposition: form-data; name=\"" + name + "\"\r\n\r\n" + value + "\r\n");
        }
    }

    private void write(String text) {
        out.writeBytes(text.getBytes(StandardCharsets.UTF_8));
    }
}
