using System.Net.Sockets;

namespace Nexid.Examples.RadiusClient;

/// <summary>Sends a request over UDP and waits for its response, retransmitting the same packet on timeout.</summary>
public sealed class RadiusTransport(string host, int port, byte[] secret, TimeSpan timeout, int attempts = 3)
{
    public async Task<RadiusPacket> SendAsync(RadiusPacket request, CancellationToken ct = default)
    {
        var bytes = request.Encode(secret);
        using var udp = new UdpClient();
        udp.Connect(host, port);
        for (var attempt = 1; attempt <= attempts; attempt++)
        {
            await udp.SendAsync(bytes, ct);
            using var wait = CancellationTokenSource.CreateLinkedTokenSource(ct);
            wait.CancelAfter(timeout);
            try
            {
                while (true)
                {
                    var received = await udp.ReceiveAsync(wait.Token);
                    try
                    {
                        return RadiusPacket.DecodeResponse(received.Buffer, request, secret);
                    }
                    catch (InvalidDataException e) when (e.Message.Contains("identifier", StringComparison.Ordinal))
                    {
                        // a late answer to an earlier request: keep waiting
                    }
                }
            }
            catch (OperationCanceledException) when (!ct.IsCancellationRequested)
            {
                Console.WriteLine($"  no answer from {host}:{port} (attempt {attempt}/{attempts})");
            }
            catch (SocketException e)
            {
                throw new IOException($"RADIUS server {host}:{port} unreachable: {e.Message}", e);
            }
        }
        throw new TimeoutException($"No answer from {host}:{port}. Is this address registered as a RADIUS client (NAS) with the same secret?");
    }
}
