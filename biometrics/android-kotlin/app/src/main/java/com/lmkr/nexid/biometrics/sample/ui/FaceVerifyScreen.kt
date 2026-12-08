package com.lmkr.nexid.biometrics.sample.ui

import androidx.camera.view.PreviewView
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.lmkr.nexid.biometrics.sample.camera.CameraCapture

@Composable
fun FaceVerifyScreen(viewModel: FaceVerifyViewModel, subjectId: String) {
    val context = LocalContext.current
    val owner = LocalLifecycleOwner.current
    val camera = remember { CameraCapture(context) }
    val previewView = remember { PreviewView(context) }
    val state by viewModel.state.collectAsStateWithLifecycle()

    LaunchedEffect(Unit) { camera.bind(owner, previewView, front = true) }

    Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        AndroidView({ previewView }, Modifier.fillMaxWidth().aspectRatio(3f / 4f))
        Button(onClick = { viewModel.verify(camera, subjectId) }, enabled = state != VerifyState.Busy, modifier = Modifier.fillMaxWidth()) {
            Text(if (state == VerifyState.Busy) "Verifying…" else "Verify face")
        }
        when (val s = state) {
            is VerifyState.Done -> Text(
                "${s.decision} · score ${s.score ?: "—"} / threshold ${s.threshold}" + (s.reason?.let { " · $it" } ?: ""),
                color = if (s.decision == "Match") Color(0xFF1F7A3A) else Color(0xFFC1121F),
                style = MaterialTheme.typography.titleMedium,
            )
            is VerifyState.Failed -> Text(s.message, color = MaterialTheme.colorScheme.error)
            else -> Unit
        }
    }
}
