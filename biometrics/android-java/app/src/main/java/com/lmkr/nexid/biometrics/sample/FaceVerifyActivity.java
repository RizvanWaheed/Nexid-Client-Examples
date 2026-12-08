package com.lmkr.nexid.biometrics.sample;

import android.Manifest;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.widget.Button;
import android.widget.TextView;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.annotation.NonNull;
import androidx.appcompat.app.AppCompatActivity;
import androidx.camera.core.CameraSelector;
import androidx.camera.core.ImageCapture;
import androidx.camera.core.ImageCaptureException;
import androidx.camera.core.ImageProxy;
import androidx.camera.core.Preview;
import androidx.camera.lifecycle.ProcessCameraProvider;
import androidx.camera.view.PreviewView;
import androidx.core.content.ContextCompat;
import com.google.common.util.concurrent.ListenableFuture;
import com.lmkr.nexid.biometrics.sample.api.Capture;
import com.lmkr.nexid.biometrics.sample.api.Modality;
import com.lmkr.nexid.biometrics.sample.api.NexidApiException;
import com.lmkr.nexid.biometrics.sample.api.NexidBiometricsClient;
import com.lmkr.nexid.biometrics.sample.api.VerificationResult;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

/** Front camera → 3 JPEG frames in memory → 1:1 face verification. Pass the subject id as extra "subjectId". */
public final class FaceVerifyActivity extends AppCompatActivity {
    private static final int FRAMES = 3;

    private final ImageCapture imageCapture = new ImageCapture.Builder()
            .setCaptureMode(ImageCapture.CAPTURE_MODE_MINIMIZE_LATENCY).setJpegQuality(92).build();
    private final Handler main = new Handler(Looper.getMainLooper());
    private AuthManager auth;
    private NexidBiometricsClient client;
    private Button verify;
    private TextView result;

    private final ActivityResultLauncher<String> cameraPermission =
            registerForActivityResult(new ActivityResultContracts.RequestPermission(), granted -> { if (granted) startCamera(); });
    private final ActivityResultLauncher<android.content.Intent> signIn =
            registerForActivityResult(new ActivityResultContracts.StartActivityForResult(), r -> {
                if (r.getData() != null) auth.handleResult(r.getData()).whenComplete((v, e) -> main.post(this::updateButton));
            });

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_face_verify);
        verify = findViewById(R.id.verify);
        result = findViewById(R.id.result);
        auth = new AuthManager(this);
        client = new NexidBiometricsClient(BuildConfig.NEXID_URL, auth::freshAccessToken);

        verify.setOnClickListener(v -> {
            if (!auth.isSignedIn()) {
                auth.signInIntent().thenAccept(intent -> main.post(() -> signIn.launch(intent)));
            } else {
                verifyFace(getIntent().getStringExtra("subjectId"));
            }
        });
        updateButton();
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
            startCamera();
        } else {
            cameraPermission.launch(Manifest.permission.CAMERA);
        }
    }

    private void updateButton() {
        verify.setText(auth.isSignedIn() ? "Verify face" : "Sign in");
    }

    private void startCamera() {
        ListenableFuture<ProcessCameraProvider> future = ProcessCameraProvider.getInstance(this);
        future.addListener(() -> {
            try {
                ProcessCameraProvider provider = future.get();
                Preview preview = new Preview.Builder().build();
                preview.setSurfaceProvider(((PreviewView) findViewById(R.id.preview)).getSurfaceProvider());
                provider.unbindAll();
                provider.bindToLifecycle(this, CameraSelector.DEFAULT_FRONT_CAMERA, preview, imageCapture);
            } catch (Exception e) {
                show("Camera unavailable: " + e.getMessage(), Color.RED);
            }
        }, ContextCompat.getMainExecutor(this));
    }

    private void verifyFace(String subjectId) {
        verify.setEnabled(false);
        show("Verifying…", Color.DKGRAY);
        captureFrames(new ArrayList<>(), FRAMES)
                .thenCompose(frames -> client.verify(Modality.FACE, subjectId, new Capture(frames, null, "Camera")))
                .whenComplete((r, e) -> main.post(() -> {
                    verify.setEnabled(true);
                    if (e == null) {
                        show(describe(r), r.isMatch() ? Color.rgb(31, 122, 58) : Color.rgb(193, 18, 31));
                    } else {
                        Throwable cause = e instanceof CompletionException && e.getCause() != null ? e.getCause() : e;
                        if (cause instanceof NexidApiException api) {
                            show(api.isCaptureRejected() ? "Please retake: " + api.detail() : api.title() + " (" + api.code() + ")", Color.RED);
                        } else {
                            show("Verification failed: " + cause.getMessage(), Color.RED);
                        }
                    }
                }));
    }

    private static String describe(VerificationResult r) {
        return r.decision + " · score " + (r.score == null ? "—" : String.format("%.2f", r.score)) + " / threshold " + r.threshold
                + (r.reason != null ? " · " + r.reason : "");
    }

    /** Takes frames 150 ms apart, in memory only. */
    private CompletableFuture<List<byte[]>> captureFrames(List<byte[]> frames, int remaining) {
        if (remaining == 0) return CompletableFuture.completedFuture(frames);
        CompletableFuture<byte[]> one = new CompletableFuture<>();
        imageCapture.takePicture(ContextCompat.getMainExecutor(this), new ImageCapture.OnImageCapturedCallback() {
            @Override
            public void onCaptureSuccess(@NonNull ImageProxy image) {
                ByteBuffer buffer = image.getPlanes()[0].getBuffer();
                byte[] bytes = new byte[buffer.remaining()];
                buffer.get(bytes);
                image.close();
                one.complete(bytes);
            }

            @Override
            public void onError(@NonNull ImageCaptureException exception) {
                one.completeExceptionally(exception);
            }
        });
        return one.thenCompose(bytes -> {
            frames.add(bytes);
            CompletableFuture<Void> pause = new CompletableFuture<>();
            main.postDelayed(() -> pause.complete(null), remaining > 1 ? 150 : 0);
            return pause.thenCompose(v -> captureFrames(frames, remaining - 1));
        });
    }

    private void show(String text, int color) {
        result.setText(text);
        result.setTextColor(color);
    }

    @Override
    protected void onDestroy() {
        client.shutdown();
        super.onDestroy();
    }
}
