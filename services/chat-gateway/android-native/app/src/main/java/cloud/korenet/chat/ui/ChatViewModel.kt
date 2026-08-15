package cloud.korenet.chat.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import cloud.korenet.chat.data.Agent
import cloud.korenet.chat.data.ChatApi
import cloud.korenet.chat.data.ChatEvent
import cloud.korenet.chat.data.ChatMessage
import java.util.UUID
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

data class ChatUiState(
    val agents: List<Agent> = emptyList(),
    val selectedAgentId: String? = null,
    val messages: List<ChatMessage> = emptyList(),
    val streaming: Boolean = false,
    val error: String? = null,
    val sessionId: String? = null,
)

class ChatViewModel(private val api: ChatApi) : ViewModel() {

    private val _state = MutableStateFlow(ChatUiState())
    val state: StateFlow<ChatUiState> = _state.asStateFlow()

    fun loadAgents() {
        viewModelScope.launch {
            val cid = UUID.randomUUID().toString()
            runCatching { withContext(Dispatchers.IO) { api.listAgents(cid) } }
                .onSuccess { agents ->
                    _state.value = _state.value.copy(
                        agents = agents,
                        selectedAgentId = _state.value.selectedAgentId ?: agents.firstOrNull()?.id,
                        error = null,
                    )
                }
                .onFailure { _state.value = _state.value.copy(error = it.message) }
        }
    }

    fun selectAgent(id: String) {
        _state.value = _state.value.copy(selectedAgentId = id)
    }

    fun send(text: String) {
        val agentId = _state.value.selectedAgentId ?: return
        if (text.isBlank() || _state.value.streaming) return

        val outgoing = _state.value.messages + ChatMessage("user", text)
        // Placeholder assistant turn that the deltas append into.
        _state.value = _state.value.copy(
            messages = outgoing + ChatMessage("assistant", ""),
            streaming = true,
            error = null,
        )

        viewModelScope.launch {
            val cid = UUID.randomUUID().toString()
            api.streamChat(agentId, outgoing, _state.value.sessionId, cid).collect { event ->
                when (event) {
                    is ChatEvent.Start ->
                        _state.value = _state.value.copy(sessionId = event.sessionId ?: _state.value.sessionId)

                    is ChatEvent.Delta -> {
                        val msgs = _state.value.messages.toMutableList()
                        val last = msgs.lastOrNull()
                        if (last != null && last.role == "assistant") {
                            msgs[msgs.lastIndex] = last.copy(content = last.content + event.text)
                            _state.value = _state.value.copy(messages = msgs)
                        }
                    }

                    is ChatEvent.Done ->
                        _state.value = _state.value.copy(
                            streaming = false,
                            sessionId = event.sessionId ?: _state.value.sessionId,
                        )

                    // Surfaced, never silently dropped - a failed stream must not
                    // look like a finished answer.
                    is ChatEvent.Failure ->
                        _state.value = _state.value.copy(streaming = false, error = event.message)
                }
            }
            if (_state.value.streaming) {
                _state.value = _state.value.copy(
                    streaming = false,
                    error = "stream ended before completion",
                )
            }
        }
    }

    fun clearError() {
        _state.value = _state.value.copy(error = null)
    }
}
