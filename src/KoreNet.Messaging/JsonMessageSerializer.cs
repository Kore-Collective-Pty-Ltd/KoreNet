using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using KoreNet.Messaging.Abstractions;

namespace KoreNet.Messaging;

public class JsonMessageSerializer : IMessageSerializer
{
    private readonly JsonSerializerOptions _options;

    public JsonMessageSerializer()
    {
        _options = new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            WriteIndented = false,
            DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
            Converters =
            {
                new JsonStringEnumConverter(JsonNamingPolicy.CamelCase)
            }
        };
    }

    public string Serialize<T>(T message)
    {
        return JsonSerializer.Serialize(message, _options);
    }

    public T? Deserialize<T>(string data)
    {
        return JsonSerializer.Deserialize<T>(data, _options);
    }

    public byte[] SerializeToBytes<T>(T message)
    {
        return Encoding.UTF8.GetBytes(Serialize(message));
    }

    public T? DeserializeFromBytes<T>(byte[] data)
    {
        return Deserialize<T>(Encoding.UTF8.GetString(data));
    }
}
