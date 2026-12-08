package com.lmkr.nexid.biometrics;

import java.util.List;

/**
 * Multipart capture for enroll, verify and identify.
 *
 * @param position RightIndex, LeftEye, RightHand ...; null = Unspecified (face, gait)
 * @param source   Camera, Scanner, Upload or Video; null = Upload
 */
public record Capture(List<CaptureImage> images, String position, String source) {

    public Capture {
        if (images == null || images.isEmpty()) {
            throw new IllegalArgumentException("A capture needs at least one image.");
        }
        images = List.copyOf(images);
    }

    public static Capture of(CaptureImage image) {
        return new Capture(List.of(image), null, null);
    }
}
