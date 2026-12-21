namespace KoreNet.Messaging.Abstractions;

public interface IMessageSerializer
{
    string Serialize<T>(T message);
    T? Deserialize<T>(string data);
    byte[] SerializeToBytes<T>(T message);
    T? DeserializeFromBytes<T>(byte[] data);
}
