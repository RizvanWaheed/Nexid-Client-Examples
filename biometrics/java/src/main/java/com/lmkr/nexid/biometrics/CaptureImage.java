package com.lmkr.nexid.biometrics;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;

/** One frame: JPEG, PNG, BMP or WebP, at most 10 MB. */
public record CaptureImage(byte[] data, String contentType, String fileName) {

    public static CaptureImage jpeg(byte[] data) {
        return new CaptureImage(data, "image/jpeg", "frame.jpg");
    }

    public static CaptureImage fromFile(Path path) throws IOException {
        String name = path.getFileName().toString();
        String lower = name.toLowerCase(Locale.ROOT);
        String type = lower.endsWith(".png") ? "image/png"
                : lower.endsWith(".bmp") ? "image/bmp"
                : lower.endsWith(".webp") ? "image/webp"
                : "image/jpeg";
        return new CaptureImage(Files.readAllBytes(path), type, name);
    }
}
