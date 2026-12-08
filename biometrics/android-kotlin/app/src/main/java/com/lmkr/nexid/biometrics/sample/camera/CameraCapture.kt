package com.lmkr.nexid.biometrics.sample.camera

import android.content.Context
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageCapture
import androidx.camera.core.ImageCaptureException
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleOwner
import kotlinx.coroutines.delay
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/** CameraX preview + in-memory JPEG capture (frames never touch disk). */
class CameraCapture(private val context: Context) {
    private val imageCapture = ImageCapture.Builder()
        .setCaptureMode(ImageCapture.CAPTURE_MODE_MINIMIZE_LATENCY)
        .setJpegQuality(92)
        .build()

    suspend fun bind(owner: LifecycleOwner, previewView: PreviewView, front: Boolean = true) {
        val provider = suspendCancellableCoroutine<ProcessCameraProvider> { cont ->
            val future = ProcessCameraProvider.getInstance(context)
            future.addListener({ cont.resume(future.get()) }, ContextCompat.getMainExecutor(context))
        }
        val preview = Preview.Builder().build().also { it.surfaceProvider = previewView.surfaceProvider }
        val selector = if (front) CameraSelector.DEFAULT_FRONT_CAMERA else CameraSelector.DEFAULT_BACK_CAMERA
        provider.unbindAll()
        provider.bindToLifecycle(owner, selector, preview, imageCapture)
    }

    /** Takes [count] JPEG frames [intervalMs] apart; several frames let the face service check liveness. */
    suspend fun captureJpegs(count: Int = 3, intervalMs: Long = 150): List<ByteArray> = List(count) { i ->
        if (i > 0) delay(intervalMs)
        captureJpeg()
    }

    private suspend fun captureJpeg(): ByteArray = suspendCancellableCoroutine { cont ->
        imageCapture.takePicture(ContextCompat.getMainExecutor(context), object : ImageCapture.OnImageCapturedCallback() {
            override fun onCaptureSuccess(image: ImageProxy) {
                image.use {
                    val buffer = it.planes[0].buffer
                    cont.resume(ByteArray(buffer.remaining()).also { bytes -> buffer.get(bytes) })
                }
            }

            override fun onError(exception: ImageCaptureException) = cont.resumeWithException(exception)
        })
    }
}
