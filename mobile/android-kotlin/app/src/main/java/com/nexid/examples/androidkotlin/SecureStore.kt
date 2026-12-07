package com.nexid.examples.androidkotlin

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.nio.ByteBuffer
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * The tokens (AppAuth's AuthState as JSON) encrypted with AES-256-GCM under a key that never leaves the Android
 * Keystore (hardware-backed where the device has it). The ciphertext lives in private SharedPreferences.
 */
class SecureStore(context: Context) {
    private val preferences = context.getSharedPreferences("nexid-secure", Context.MODE_PRIVATE)

    fun write(plaintext: String) {
        val cipher = Cipher.getInstance(TRANSFORMATION).apply { init(Cipher.ENCRYPT_MODE, key()) }
        val sealed = cipher.doFinal(plaintext.toByteArray())
        val out = ByteBuffer.allocate(1 + cipher.iv.size + sealed.size).put(cipher.iv.size.toByte()).put(cipher.iv).put(sealed)
        preferences.edit().putString(PREFERENCE, Base64.encodeToString(out.array(), Base64.NO_WRAP)).apply()
    }

    /** The stored text, or null when there is none or it no longer decrypts (key removed, app reinstalled). */
    fun read(): String? {
        val stored = preferences.getString(PREFERENCE, null) ?: return null
        return runCatching {
            val input = ByteBuffer.wrap(Base64.decode(stored, Base64.NO_WRAP))
            val iv = ByteArray(input.get().toInt()).also { input.get(it) }
            val sealed = ByteArray(input.remaining()).also { input.get(it) }
            val cipher = Cipher.getInstance(TRANSFORMATION).apply { init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, iv)) }
            String(cipher.doFinal(sealed))
        }.getOrElse {
            clear()
            null
        }
    }

    fun clear() = preferences.edit().remove(PREFERENCE).apply()

    private fun key(): SecretKey {
        val keyStore = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (keyStore.getKey(KEY_ALIAS, null) as? SecretKey)?.let { return it }
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").run {
            init(
                KeyGenParameterSpec.Builder(KEY_ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                    .setKeySize(256)
                    .build(),
            )
            generateKey()
        }
    }

    private companion object {
        const val KEY_ALIAS = "nexid-example-tokens"
        const val PREFERENCE = "auth_state"
        const val TRANSFORMATION = "AES/GCM/NoPadding"
    }
}
