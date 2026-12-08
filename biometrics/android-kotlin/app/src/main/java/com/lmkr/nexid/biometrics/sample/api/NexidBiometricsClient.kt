package com.lmkr.nexid.biometrics.sample.api

import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.TimeUnit

/**
 * Coroutine client for the Nexid Biometrics gateway. [accessToken] returns the signed-in user's token
 * (AppAuth: authorization code + PKCE). Never embed a client secret in the app.
 */
class NexidBiometricsClient(baseUrl: String, private val accessToken: suspend () -> String) {
    private val json = Json { ignoreUnknownKeys = true; explicitNulls = false }

    private val api: NexidApi = Retrofit.Builder()
        .baseUrl(baseUrl.trimEnd('/') + "/")
        .client(
            OkHttpClient.Builder()
                .addInterceptor(authInterceptor())
                .callTimeout(60, TimeUnit.SECONDS)
                .readTimeout(60, TimeUnit.SECONDS)
                .build(),
        )
        .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
        .build()
        .create(NexidApi::class.java)

    suspend fun createSubject(externalId: String, displayName: String? = null) = call { api.createSubject(CreateSubjectRequest(externalId, displayName)) }
    suspend fun getSubject(id: String) = call { api.getSubject(id) }
    suspend fun findSubject(externalId: String) = call { api.findSubject(externalId) }

    /** Pages through the organisation's subjects, newest first; [search] is the exact external id or the start of the display name. */
    suspend fun listSubjects(search: String? = null, externalId: String? = null, linkedToUser: Boolean? = null, skip: Int? = null, take: Int? = null) =
        call { api.listSubjects(search?.ifBlank { null }, externalId?.ifBlank { null }, linkedToUser, skip, take) }

    /** Renames, suspends or reactivates a subject; null arguments are left unchanged (scope biometrics.admin). */
    suspend fun updateSubject(id: String, displayName: String? = null, status: String? = null) =
        call { api.updateSubject(id, UpdateSubjectRequest(displayName, status)) }
    suspend fun setSubjectStatus(id: String, status: String) = call { api.setSubjectStatus(id, mapOf("status" to status)) }
    suspend fun deleteSubject(id: String) {
        call { api.deleteSubject(id) }.let { if (!it.isSuccessful) throw problem(HttpException(it)) }
    }

    suspend fun modalities() = call { api.modalities() }
    suspend fun subjectTemplates(subjectId: String) = call { api.subjectTemplates(subjectId) }
    suspend fun capabilities(slug: String) = call { api.capabilities(slug) }

    /** externalId registers the subject implicitly in Standalone deployments. */
    suspend fun enroll(slug: String, subjectId: String, capture: Capture, externalId: String? = null) =
        call { api.enroll(slug, subjectId, fields(capture, "externalId" to externalId), parts(capture)) }

    /** 1:1. NoMatch and Rejected are results, not exceptions. */
    suspend fun verify(slug: String, subjectId: String, capture: Capture) =
        call { api.verify(slug, subjectId, fields(capture), parts(capture)) }

    suspend fun identify(slug: String, capture: Capture, maxCandidates: Int? = null) =
        call { api.identify(slug, fields(capture, "maxCandidates" to maxCandidates?.toString()), parts(capture)) }

    suspend fun templates(slug: String, subjectId: String) = call { api.templates(slug, subjectId) }
    suspend fun deleteTemplate(slug: String, subjectId: String, templateId: String) {
        call { api.deleteTemplate(slug, subjectId, templateId) }.let { if (!it.isSuccessful) throw problem(HttpException(it)) }
    }

    /** Erases every template of the subject in this modality only (the subject itself stays). */
    suspend fun eraseSubject(slug: String, subjectId: String) {
        call { api.eraseSubject(slug, subjectId) }.let { if (!it.isSuccessful) throw problem(HttpException(it)) }
    }

    // ------------------------------------------------------------ helpers
    /** OkHttp runs interceptors on its worker threads, so waiting for a token refresh here is safe. */
    private fun authInterceptor() = Interceptor { chain ->
        val token = runBlocking { accessToken() }
        chain.proceed(chain.request().newBuilder().header("Authorization", "Bearer $token").header("Accept", "application/json").build())
    }

    private suspend fun <T> call(block: suspend () -> T): T {
        try {
            return block()
        } catch (e: HttpException) {
            throw problem(e)
        }
    }

    /** RFC 9457 problem details as [NexidApiException] (also for endpoints that return a raw Response). */
    private fun problem(e: HttpException): NexidApiException {
        val response = e.response()
        val body = response?.errorBody()?.string().orEmpty()
        val p = runCatching { json.decodeFromString(ProblemDetails.serializer(), body) }.getOrNull()
        return NexidApiException(
            status = e.code(),
            code = p?.code ?: "http.${e.code()}",
            title = p?.title ?: e.message(),
            detail = p?.detail ?: p?.title ?: body.take(500),
            traceId = p?.traceId,
            retryAfterSeconds = response?.headers()?.get("Retry-After")?.toLongOrNull(),
        )
    }

    private fun fields(capture: Capture, vararg extra: Pair<String, String?>): Map<String, RequestBody> {
        require(capture.images.isNotEmpty()) { "A capture needs at least one image." }
        val text = "text/plain".toMediaType()
        return buildMap {
            capture.position?.let { put("position", it.toRequestBody(text)) }
            capture.source?.let { put("source", it.toRequestBody(text)) }
            extra.forEach { (k, v) -> if (v != null) put(k, v.toRequestBody(text)) }
        }
    }

    private fun parts(capture: Capture): List<MultipartBody.Part> = capture.images.mapIndexed { i, img ->
        MultipartBody.Part.createFormData("images", "frame-$i.jpg", img.bytes.toRequestBody(img.contentType.toMediaType()))
    }
}
