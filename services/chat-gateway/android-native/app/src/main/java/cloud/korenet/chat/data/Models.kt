package cloud.korenet.chat.data

/** One turn in a conversation. */
data class ChatMessage(
    val role: String,
    val content: String,
)

/** An agent as returned by GET /api/agents. */
data class Agent(
    val id: String,
    val name: String,
    val description: String,
)

/**
 * A decoded frame from the POST /api/chat SSE stream. The gateway emits
 * `start`, `delta`, `error` and `done`.
 */
sealed interface ChatEvent {
    data class Start(val agentId: String, val correlationId: String, val sessionId: String?) : ChatEvent

    data class Delta(val text: String) : ChatEvent

    data class Done(
        val model: String?,
        val provider: String?,
        val sessionId: String?,
        val correlationId: String?,
    ) : ChatEvent

    data class Failure(val message: String) : ChatEvent
}
