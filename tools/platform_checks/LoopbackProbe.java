import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.Base64;

/** Standalone ordinary TCP framing/EOF check. No TLS or fault injection. */
public final class LoopbackProbe {
    private static final int LIMIT = 8192;
    private static final int TIMEOUT = 5000;

    private static byte[] receive(DataInputStream in) throws IOException {
        int length = in.readInt();
        if (length < 0 || length > LIMIT) throw new IOException("invalid frame length");
        byte[] data = new byte[length];
        in.readFully(data);
        return data;
    }

    private static void send(DataOutputStream out, byte[] data) throws IOException {
        out.writeInt(data.length);
        out.write(data);
        out.flush();
    }

    private static void client(int port, byte[] expected) throws IOException {
        if (port < 1 || port > 65535) throw new IOException("invalid port");
        try (Socket socket = new Socket()) {
            socket.connect(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), port), TIMEOUT);
            socket.setSoTimeout(TIMEOUT);
            send(new DataOutputStream(socket.getOutputStream()), expected);
            socket.shutdownOutput();
            DataInputStream input = new DataInputStream(socket.getInputStream());
            if (!Arrays.equals(receive(input), expected)) throw new IOException("echo mismatch");
            if (input.read() != -1) throw new IOException("missing orderly EOF");
        }
        System.out.println("OK client bytes=" + expected.length);
    }

    private static void server(String portFile, byte[] expected) throws IOException {
        try (ServerSocket listener = new ServerSocket()) {
            listener.bind(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), 0), 1);
            listener.setSoTimeout(TIMEOUT);
            Files.write(Paths.get(portFile), (listener.getLocalPort() + "\n").getBytes(StandardCharsets.US_ASCII),
                    StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
            try (Socket socket = listener.accept()) {
                socket.setSoTimeout(TIMEOUT);
                DataInputStream input = new DataInputStream(socket.getInputStream());
                byte[] data = receive(input);
                if (!Arrays.equals(data, expected)) throw new IOException("request mismatch");
                if (input.read() != -1) throw new EOFException("missing request EOF");
                send(new DataOutputStream(socket.getOutputStream()), data);
                socket.shutdownOutput();
            }
        }
        System.out.println("OK server bytes=" + expected.length);
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 3) throw new IllegalArgumentException("mode, endpoint, base64 payload required");
        byte[] data = Base64.getDecoder().decode(args[2]);
        if (data.length > LIMIT) throw new IllegalArgumentException("payload too large");
        if (args[0].equals("client")) client(Integer.parseInt(args[1]), data);
        else if (args[0].equals("server")) server(args[1], data);
        else throw new IllegalArgumentException("unknown mode");
    }
}
