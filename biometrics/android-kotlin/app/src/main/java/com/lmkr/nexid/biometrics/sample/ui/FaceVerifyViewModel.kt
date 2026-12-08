package com.lmkr.nexid.biometrics.sample.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.lmkr.nexid.biometrics.sample.api.Capture
import com.lmkr.nexid.biometrics.sample.api.CaptureImage
import com.lmkr.nexid.biometrics.sample.api.Modality
import com.lmkr.nexid.biometrics.sample.api.NexidApiException
import com.lmkr.nexid.biometrics.sample.api.NexidBiometricsClient
import com.lmkr.nexid.biometrics.sample.camera.CameraCapture
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed interface VerifyState {
    data object Idle : VerifyState
    data object Busy : VerifyState
    data class Done(val decision: String, val score: Double?, val threshold: Double, val reason: String?) : VerifyState
    data class Failed(val message: String) : VerifyState
}

class FaceVerifyViewModel(private val client: NexidBiometricsClient) : ViewModel() {
    private val _state = MutableStateFlow<VerifyState>(VerifyState.Idle)
    val state: StateFlow<VerifyState> = _state.asStateFlow()

    fun verify(camera: CameraCapture, subjectId: String) {
        _state.value = VerifyState.Busy
        viewModelScope.launch {
            _state.value = try {
                val frames = camera.captureJpegs(3).map { CaptureImage(it) }
                val r = client.verify(Modality.FACE, subjectId, Capture(frames, source = "Camera"))
                VerifyState.Done(r.decision, r.score, r.threshold, r.reason)
            } catch (e: NexidApiException) {
                VerifyState.Failed(if (e.isCaptureRejected) "Please retake: ${e.detail}" else "${e.title} (${e.code})")
            } catch (e: Exception) {
                VerifyState.Failed(e.message ?: "Verification failed")
            }
        }
    }
}
