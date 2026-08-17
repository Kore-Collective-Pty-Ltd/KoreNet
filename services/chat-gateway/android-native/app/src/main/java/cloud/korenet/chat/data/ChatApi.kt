package cloud.korenet.chat.data

import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOn
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject

/**
 * Client for the KoreNet chat-gateway.
 *
 * Every request carries a correlationId, and streaming errors are surfaced as
 * [ChatEvent.Failure] rather than swallowed - a dropped stream must never look
 * like a completed answer.
 */
class ChatApi(
    private val baseUrl: String,
    private val tokenProvider: () -> String? = { null },
) {
    private val client = OkHttpClient.Builder()
        .connectTimeout(20, TimeUnit.SECONDS)
        .readTimeout(0, TimeUnit.MILLISECONDS)   // streaming: no read timeout
        .build()

    private fun Request.Builder.withAuth(correlationId: String) = apply {
        header("x-correlation-id", correlationId)
        tokenProvider()?.let { header("Authorization", "Bearer $it") }
    }

    fun listAgents(correlationId: String): List<Agent> {
        val request = Request.Builder()
            .url("$baseUrl/api/agents")
            .get()
            .withAuth(correlationId)
            .build()

        client.newCall(request).execute().use { response ->
            if (!response.isSuccessful) {
                throw IOException("GET /api/agents failed: HTTP ${response.code}")
            }
            val body = response.body?.string().orEmpty()
            val agents = JSONObject(body).optJSONArray("agents") ?: JSONArray()
            return (0 until agents.length()).map { i ->
                val o = agents.getJSONObject(i)
                Agent(
                    id = o.optString("id"),
                    name = o.optString("name", o.optString("id")),
                    description = o.optString("description"),
                )
            }
        }
    }

    /**
     * Streams a reply. Emits [ChatEvent]s as the gateway produces them; the
     * flow completes when `done` arrives or the stream closes.
     */
    fun streamChat(
        agentId: String,
        messages: List<ChatMessage>,
        sessionId: String?,
        correlationId: String,
    ): Flow<ChatEvent> = flow {
        val payload = JSONObject().apply {
            put("agentId", agentId)
            put("messages", JSONArray().apply {
                messages.forEach {
                    put(JSONObject().put("role", it.role).put("content", it.content))
                }
            })
            put("useMemory", true)
            sessionId?.let { put("sessionId", it) }
        }

        val request = Request.Builder()
            .url("$baseUrl/api/chat")
            .post(payload.toString().toRequestBody("application/json".toMediaType()))
            .header("Accept", "text/event-stream")
            .withAuth(correlationId)
            .build()

        client.newCall(request).execute().use { response ->
            if (!response.isSuccessful) {
                emit(ChatEvent.Failure("chat failed: HTTP ${response.code}"))
                return@flow
            }
            val source = response.body?.source()
                ?: run {
                    emit(ChatEvent.Failure("chat failed: empty response body"))
                    return@flow
                }

            while (!source.exhausted()) {
                val line = source.readUtf8Line() ?: break
                if (!line.startsWith("data:")) continue
                val json = line.removePrefix("data:").trim()
                if (json.isEmpty()) continue

                val event = runCatching { decode(JSONObject(json)) }.getOrElse {
                    ChatEvent.Failure("malformed stream frame: ${it.message}")
                }
                emit(event)
                if (event is ChatEvent.Done || event is ChatEvent.Failure) return@flow
            }
        }
    }.flowOn(Dispatchers.IO)

    private fun decode(o: JSONObject): ChatEvent = when (o.optString("type")) {
        "start" -> ChatEvent.Start(
            agentId = o.optString("agentId"),
            correlationId = o.optString("correlationId"),
            sessionId = o.optString("sessionId").ifEmpty { null },
        )
        "delta" -> ChatEvent.Delta(o.optString("text"))
        "done" -> ChatEvent.Done(
            model = o.optString("model").ifEmpty { null },
            provider = o.optString("provider").ifEmpty { null },
            sessionId = o.optString("sessionId").ifEmpty { null },
            correlationId = o.optString("correlationId").ifEmpty { null },
        )
        "error" -> ChatEvent.Failure(o.optString("message", "unknown gateway error"))
        else -> ChatEvent.Failure("unrecognised event type '${o.optString("type")}'")
    }
}
