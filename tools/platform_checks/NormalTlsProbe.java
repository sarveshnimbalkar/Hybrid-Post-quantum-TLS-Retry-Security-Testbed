import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.KeyStore;
import java.util.Arrays;
import java.util.Base64;
import javax.net.ssl.*;

/** Normal authenticated TLS 1.3 only; defaults for ciphers and named groups. */
public final class NormalTlsProbe {
    private static KeyStore store(Path path) throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (var input = Files.newInputStream(path)) {
            store.load(input, System.getenv("NORMAL_TLS_STORE_PASSWORD").toCharArray());
        }
        return store;
    }

    private static SSLContext context(Path path, boolean server) throws Exception {
        KeyStore keys = store(path);
        KeyStore trust = KeyStore.getInstance("PKCS12");
        trust.load(null, null);
        trust.setCertificateEntry("fixture", keys.getCertificate("fixture"));
        var tm = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        tm.init(trust);
        KeyManager[] managers = null;
        if (server) {
            var km = KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());
            km.init(keys, System.getenv("NORMAL_TLS_STORE_PASSWORD").toCharArray());
            managers = km.getKeyManagers();
        }
        SSLContext context = SSLContext.getInstance("TLSv1.3");
        context.init(managers, tm.getTrustManagers(), null);
        return context;
    }

    private static void export(Path path, Path directory) throws Exception {
        KeyStore keys = store(path);
        byte[] certificate = keys.getCertificate("fixture").getEncoded();
        byte[] key = keys.getKey("fixture", System.getenv("NORMAL_TLS_STORE_PASSWORD").toCharArray()).getEncoded();
        pem(directory.resolve("cert.pem"), "CERTIFICATE", certificate);
        pem(directory.resolve("key.pem"), "PRIVATE KEY", key);
    }

    private static void pem(Path path, String label, byte[] bytes) throws Exception {
        String text = "-----BEGIN " + label + "-----\n"
                + Base64.getMimeEncoder(64, new byte[]{10}).encodeToString(bytes)
                + "\n-----END " + label + "-----\n";
        Files.writeString(path, text, StandardCharsets.US_ASCII, StandardOpenOption.CREATE_NEW);
    }

    private static byte[] receive(DataInputStream input) throws Exception {
        int count = input.readInt();
        if (count < 0 || count > 8192) throw new IllegalArgumentException("invalid frame");
        byte[] data = new byte[count];
        input.readFully(data);
        return data;
    }

    private static void send(SSLSocket socket, byte[] data) throws Exception {
        var output = new DataOutputStream(socket.getOutputStream());
        output.writeInt(data.length);
        output.write(data);
        output.flush();
    }

    private static void report(SSLSocket socket, String role, int count) {
        var session = socket.getSession();
        if (!session.getProtocol().equals("TLSv1.3")) throw new IllegalStateException("TLS 1.3 required");
        System.out.println("{\"role\":\"" + role + "\",\"bytes\":" + count
                + ",\"protocol\":\"" + session.getProtocol()
                + "\",\"cipher\":\"" + session.getCipherSuite() + "\"}");
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 3 && args[0].equals("export")) {
            export(Path.of(args[1]), Path.of(args[2]));
            return;
        }
        if (args.length != 4) throw new IllegalArgumentException("mode store endpoint payload required");
        byte[] data = Base64.getDecoder().decode(args[3]);
        if (data.length > 8192) throw new IllegalArgumentException("payload too large");
        boolean server = args[0].equals("server");
        SSLContext context = context(Path.of(args[1]), server);
        if (server) {
            try (var listener = (SSLServerSocket) context.getServerSocketFactory().createServerSocket()) {
                listener.setEnabledProtocols(new String[]{"TLSv1.3"});
                listener.bind(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), 0), 1);
                listener.setSoTimeout(5000);
                Files.writeString(Path.of(args[2]), listener.getLocalPort() + "\n", StandardOpenOption.CREATE_NEW);
                try (var socket = (SSLSocket) listener.accept()) {
                    socket.setSoTimeout(5000);
                    socket.startHandshake();
                    var input = new DataInputStream(socket.getInputStream());
                    if (!Arrays.equals(receive(input), data)) throw new IllegalStateException("request mismatch");
                    send(socket, data);
                    if (input.read() != -1) throw new IllegalStateException("expected TLS closure");
                    report(socket, "server", data.length);
                }
            }
        } else if (args[0].equals("client")) {
            int port = Integer.parseInt(args[2]);
            try (Socket raw = new Socket()) {
                raw.connect(new InetSocketAddress("127.0.0.1", port), 5000);
                try (var socket = (SSLSocket) context.getSocketFactory().createSocket(raw, "localhost", port, true)) {
                    socket.setSoTimeout(5000);
                    var parameters = socket.getSSLParameters();
                    parameters.setProtocols(new String[]{"TLSv1.3"});
                    parameters.setEndpointIdentificationAlgorithm("HTTPS");
                    socket.setSSLParameters(parameters);
                    socket.startHandshake();
                    send(socket, data);
                    if (!Arrays.equals(receive(new DataInputStream(socket.getInputStream())), data))
                        throw new IllegalStateException("echo mismatch");
                    report(socket, "client", data.length);
                }
            }
        } else throw new IllegalArgumentException("unknown mode");
    }
}
