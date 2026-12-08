package com.lmkr.nexid.biometrics.sample

import android.Manifest
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.viewmodel.compose.viewModel
import com.lmkr.nexid.biometrics.sample.api.NexidBiometricsClient
import com.lmkr.nexid.biometrics.sample.auth.AuthManager
import com.lmkr.nexid.biometrics.sample.ui.FaceVerifyScreen
import com.lmkr.nexid.biometrics.sample.ui.FaceVerifyViewModel
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    private lateinit var auth: AuthManager
    private var signedIn by mutableStateOf(false)

    private val signIn = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        result.data?.let { data -> lifecycleScope.launch { runCatching { auth.handleResult(data) }; signedIn = auth.isSignedIn } }
    }
    private val cameraPermission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        auth = AuthManager(this)
        cameraPermission.launch(Manifest.permission.CAMERA)
        val client = NexidBiometricsClient(BuildConfig.NEXID_URL) { auth.accessToken() }
        // The subject to verify, e.g. from a search screen or a scanned CNIC lookup.
        val subjectId = intent.getStringExtra("subjectId").orEmpty()

        setContent {
            MaterialTheme {
                if (!signedIn) {
                    Button(onClick = { lifecycleScope.launch { signIn.launch(auth.signInIntent()) } }) { Text("Sign in") }
                } else {
                    val vm: FaceVerifyViewModel = viewModel(factory = object : ViewModelProvider.Factory {
                        @Suppress("UNCHECKED_CAST")
                        override fun <T : ViewModel> create(modelClass: Class<T>): T = FaceVerifyViewModel(client) as T
                    })
                    FaceVerifyScreen(vm, subjectId)
                }
            }
        }
    }
}
