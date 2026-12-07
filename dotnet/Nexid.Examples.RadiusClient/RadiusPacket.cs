using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text;

namespace Nexid.Examples.RadiusClient;

/// <summary>
/// A RADIUS packet (RFC 2865): code, identifier, 16-byte authenticator, attributes. Builds Access-Request and
/// Status-Server packets with a Message-Authenticator (RFC 3579 §3.2, first attribute — BlastRADIUS, CVE-2024-3596) and
/// validates responses (Response Authenticator and Message-Authenticator).
/// </summary>
public sealed class RadiusPacket
{
    public const byte AccessRequest = 1, AccessAccept = 2, AccessReject = 3, AccessChallenge = 11, StatusServer = 12;
    public const byte UserName = 1, UserPassword = 2, FilterId = 11, ReplyMessage = 18, State = 24, Class = 25, NasIdentifier = 32, MessageAuthenticator = 80;

    public byte Code { get; }
    public byte Identifier { get; }
    public byte[] Authenticator { get; }
    public List<(byte Type, byte[] Value)> Attributes { get; } = [];

    private RadiusPacket(byte code, byte identifier, byte[] authenticator)
    {
        Code = code;
        Identifier = identifier;
        Authenticator = authenticator;
    }

    public static RadiusPacket NewRequest(byte code) =>
        new(code, (byte)RandomNumberGenerator.GetInt32(256), RandomNumberGenerator.GetBytes(16));

    public RadiusPacket Add(byte type, string value) => Add(type, Encoding.UTF8.GetBytes(value));

    public RadiusPacket Add(byte type, byte[] value)
    {
        if (value.Length > 253) throw new ArgumentException("A RADIUS attribute holds at most 253 bytes.", nameof(value));
        Attributes.Add((type, value));
        return this;
    }

    /// <summary>User-Password hidden with the shared secret and the request authenticator (RFC 2865 §5.2).</summary>
    public RadiusPacket AddPassword(string password, byte[] secret)
    {
        var plain = Encoding.UTF8.GetBytes(password);
        if (plain.Length > 128) throw new ArgumentException("A PAP password is at most 128 bytes.", nameof(password));
        var padded = new byte[Math.Max(16, (plain.Length + 15) / 16 * 16)];
        plain.CopyTo(padded, 0);
        var hidden = new byte[padded.Length];
        var previous = Authenticator;
        for (var offset = 0; offset < padded.Length; offset += 16)
        {
            var b = MD5.HashData([.. secret, .. previous]);
            for (var i = 0; i < 16; i++) hidden[offset + i] = (byte)(padded[offset + i] ^ b[i]);
            previous = hidden[offset..(offset + 16)];
        }
        return Add(UserPassword, hidden);
    }

    /// <summary>Serialises the request with Message-Authenticator as the first attribute, signed with HMAC-MD5.</summary>
    public byte[] Encode(byte[] secret)
    {
        var attributes = new List<(byte Type, byte[] Value)> { (MessageAuthenticator, new byte[16]) };
        attributes.AddRange(Attributes.Where(a => a.Type != MessageAuthenticator));
        var packet = Serialize(Code, Identifier, Authenticator, attributes);
        var mac = HMACMD5.HashData(secret, packet);
        mac.CopyTo(packet, 20 + 2); // first attribute: type(1) length(1) value(16)
        return packet;
    }

    /// <summary>Parses and validates a response to <paramref name="request"/>; throws if it was not produced with the shared secret.</summary>
    public static RadiusPacket DecodeResponse(byte[] data, RadiusPacket request, byte[] secret)
    {
        if (data.Length < 20) throw new InvalidDataException("RADIUS packet too short.");
        var length = BinaryPrimitives.ReadUInt16BigEndian(data.AsSpan(2));
        if (length < 20 || length > data.Length) throw new InvalidDataException("Invalid RADIUS length.");
        if (data[1] != request.Identifier) throw new InvalidDataException("Response to another request (identifier mismatch).");

        // Response Authenticator = MD5(Code + ID + Length + RequestAuth + Attributes + Secret)
        var check = data[..length];
        request.Authenticator.CopyTo(check, 4);
        var expected = MD5.HashData([.. check, .. secret]);
        if (!CryptographicOperations.FixedTimeEquals(expected, data.AsSpan(4, 16)))
            throw new InvalidDataException("Response Authenticator mismatch: wrong shared secret?");

        var response = new RadiusPacket(data[0], data[1], data[4..20]);
        var messageAuthenticatorOffset = -1;
        for (var offset = 20; offset + 2 <= length;)
        {
            var type = data[offset];
            var size = data[offset + 1];
            if (size < 2 || offset + size > length) throw new InvalidDataException("Malformed attribute.");
            if (type == MessageAuthenticator) messageAuthenticatorOffset = offset + 2;
            response.Attributes.Add((type, data[(offset + 2)..(offset + size)]));
            offset += size;
        }

        // Message-Authenticator of a response: HMAC-MD5 over the packet with the request authenticator and a zeroed MA.
        if (messageAuthenticatorOffset < 0) throw new InvalidDataException("Response without Message-Authenticator.");
        var signed = data[..length];
        request.Authenticator.CopyTo(signed, 4);
        Array.Clear(signed, messageAuthenticatorOffset, 16);
        if (!CryptographicOperations.FixedTimeEquals(HMACMD5.HashData(secret, signed), data.AsSpan(messageAuthenticatorOffset, 16)))
            throw new InvalidDataException("Message-Authenticator mismatch.");
        return response;
    }

    public IEnumerable<string> Strings(byte type) => Attributes.Where(a => a.Type == type).Select(a => Encoding.UTF8.GetString(a.Value));

    public byte[]? Bytes(byte type) => Attributes.FirstOrDefault(a => a.Type == type).Value;

    private static byte[] Serialize(byte code, byte identifier, byte[] authenticator, IEnumerable<(byte Type, byte[] Value)> attributes)
    {
        using var stream = new MemoryStream();
        stream.Write([code, identifier, 0, 0]);
        stream.Write(authenticator);
        foreach (var (type, value) in attributes)
        {
            stream.WriteByte(type);
            stream.WriteByte((byte)(value.Length + 2));
            stream.Write(value);
        }
        var packet = stream.ToArray();
        if (packet.Length > 4096) throw new InvalidOperationException("RADIUS packets are at most 4096 bytes.");
        BinaryPrimitives.WriteUInt16BigEndian(packet.AsSpan(2), (ushort)packet.Length);
        return packet;
    }
}
