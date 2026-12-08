package com.lmkr.nexid.biometrics.sample.api

import okhttp3.MultipartBody
import okhttp3.RequestBody
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Part
import retrofit2.http.PartMap
import retrofit2.http.Path
import retrofit2.http.Query

/** Retrofit description of the gateway. Use [NexidBiometricsClient] rather than calling this directly. */
interface NexidApi {
    @POST("v1/biometrics/subjects")
    suspend fun createSubject(@Body body: CreateSubjectRequest): Subject

    @GET("v1/biometrics/subjects/{id}")
    suspend fun getSubject(@Path("id") id: String): Subject

    @GET("v1/biometrics/subjects")
    suspend fun listSubjects(
        @Query("search") search: String?, @Query("externalId") externalId: String?, @Query("linkedToUser") linkedToUser: Boolean?,
        @Query("skip") skip: Int?, @Query("take") take: Int?,
    ): SubjectPage

    @PATCH("v1/biometrics/subjects/{id}")
    suspend fun updateSubject(@Path("id") id: String, @Body body: UpdateSubjectRequest): Subject

    @GET("v1/biometrics/subjects/{id}/templates")
    suspend fun subjectTemplates(@Path("id") subjectId: String): SubjectTemplates

    @GET("v1/biometrics/subjects/lookup")
    suspend fun findSubject(@Query("externalId") externalId: String): Subject

    @PATCH("v1/biometrics/subjects/{id}/status")
    suspend fun setSubjectStatus(@Path("id") id: String, @Body body: Map<String, String>): Subject

    @DELETE("v1/biometrics/subjects/{id}")
    suspend fun deleteSubject(@Path("id") id: String): retrofit2.Response<Unit>

    @GET("v1/biometrics/modalities")
    suspend fun modalities(): List<Capabilities>

    @GET("v1/biometrics/{slug}/capabilities")
    suspend fun capabilities(@Path("slug") slug: String): Capabilities

    @Multipart
    @POST("v1/biometrics/{slug}/subjects/{id}/enrollments")
    suspend fun enroll(@Path("slug") slug: String, @Path("id") subjectId: String, @PartMap fields: Map<String, @JvmSuppressWildcards RequestBody>, @Part images: List<MultipartBody.Part>): EnrollmentResult

    @Multipart
    @POST("v1/biometrics/{slug}/subjects/{id}/verifications")
    suspend fun verify(@Path("slug") slug: String, @Path("id") subjectId: String, @PartMap fields: Map<String, @JvmSuppressWildcards RequestBody>, @Part images: List<MultipartBody.Part>): VerificationResult

    @Multipart
    @POST("v1/biometrics/{slug}/identifications")
    suspend fun identify(@Path("slug") slug: String, @PartMap fields: Map<String, @JvmSuppressWildcards RequestBody>, @Part images: List<MultipartBody.Part>): IdentificationResult

    @GET("v1/biometrics/{slug}/subjects/{id}/templates")
    suspend fun templates(@Path("slug") slug: String, @Path("id") subjectId: String): List<TemplateSummary>

    @DELETE("v1/biometrics/{slug}/subjects/{id}/templates/{templateId}")
    suspend fun deleteTemplate(@Path("slug") slug: String, @Path("id") subjectId: String, @Path("templateId") templateId: String): retrofit2.Response<Unit>

    @DELETE("v1/biometrics/{slug}/subjects/{id}")
    suspend fun eraseSubject(@Path("slug") slug: String, @Path("id") subjectId: String): retrofit2.Response<Unit>
}
