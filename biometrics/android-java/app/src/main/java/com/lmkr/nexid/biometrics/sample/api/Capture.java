package com.lmkr.nexid.biometrics.sample.api;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** JPEG frames plus optional position (fingers, eyes, hands, ears) and source (Camera, Scanner, Upload, Video). */
public final class Capture {
    public final List<byte[]> jpegFrames;
    public final String position;
    public final String source;

    public Capture(List<byte[]> jpegFrames, String position, String source) {
        if (jpegFrames == null || jpegFrames.isEmpty()) {
            throw new IllegalArgumentException("A capture needs at least one image.");
        }
        this.jpegFrames = Collections.unmodifiableList(new ArrayList<>(jpegFrames));
        this.position = position;
        this.source = source;
    }
}
