package cloud.korenet.chat.data

import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class ChatApiTest {

    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    private fun api() = ChatApi(server.url("/").toString().trimEnd('/'))

    @Test
    fun `decodes the gateway SSE frames in order`() = runBlocking {
        server.enqueue(
            MockResponse()
                .setHeader("Content-Type", "text/event-stream")
                .setBody(
                    """
                    data: {"type":"start","agentId":"benjii-prime","correlationId":"cid-1","sessionId":"s-1"}

                    data: {"type":"delta","text":"Hello "}

                    data: {"type":"delta","text":"world"}

                    data: {"type":"done","model":"claude-opus-5","provider":"anthropic","sessionId":"s-1","correlationId":"cid-1"}

                    """.trimIndent()
                )
        )

        val events = api().streamChat(
            agentId = "benjii-prime",
            messages = listOf(ChatMessage("user", "hi")),
            sessionId = null,
            correlationId = "cid-1",
        ).toList()

        assertEquals(4, events.size)
        assertEquals("s-1", (events[0] as ChatEvent.Start).sessionId)
        assertEquals("Hello ", (events[1] as ChatEvent.Delta).text)
        assertEquals("world", (events[2] as ChatEvent.Delta).text)
        assertEquals("claude-opus-5", (events[3] as ChatEvent.Done).model)
    }

    @Test
    fun `surfaces a gateway error frame instead of completing silently`() = runBlocking {
        server.enqueue(
            MockResponse()
                .setHeader("Content-Type", "text/event-stream")
                .setBody("data: {\"type\":\"error\",\"message\":\"upstream refused\"}\n\n")
        )

        val events = api().streamChat("a", listOf(ChatMessage("user", "hi")), null, "cid").toList()

        assertEquals(1, events.size)
        assertEquals("upstream refused", (events[0] as ChatEvent.Failure).message)
    }

    @Test
    fun `reports a non-2xx response rather than returning an empty answer`() = runBlocking {
        server.enqueue(MockResponse().setResponseCode(503))

        val events = api().streamChat("a", listOf(ChatMessage("user", "hi")), null, "cid").toList()

        assertTrue(events.single() is ChatEvent.Failure)
        assertTrue((events.single() as ChatEvent.Failure).message.contains("503"))
    }

    @Test
    fun `malformed frame becomes a failure, not a dropped turn`() = runBlocking {
        server.enqueue(
            MockResponse()
                .setHeader("Content-Type", "text/event-stream")
                .setBody("data: {not json}\n\n")
        )

        val events = api().streamChat("a", listOf(ChatMessage("user", "hi")), null, "cid").toList()

        assertTrue(events.single() is ChatEvent.Failure)
    }

    @Test
    fun `parses the agent list`() {
        server.enqueue(
            MockResponse().setBody(
                """{"agents":[{"id":"benjii-prime","name":"Benjii Prime","description":"orchestrator"}],"count":1}"""
            )
        )

        val agents = api().listAgents("cid")

        assertEquals(1, agents.size)
        assertEquals("benjii-prime", agents[0].id)
        assertEquals("Benjii Prime", agents[0].name)
    }
}
