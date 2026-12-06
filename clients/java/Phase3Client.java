import javax.net.ssl.*;
import java.io.*;
import java.net.*;
import java.nio.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.security.*;
import java.security.cert.CertificateFactory;
import java.util.*;
import java.util.concurrent.*;

/** Synthetic loopback-only TLS client; retry decisions are explicit project code. */
public class Phase3Client {
    record Config(int port, Path ca, String operation, String[] groups, String profile) {}

    static Config config(String[] args) {
        Set<String> keys=Set.of("--port","--ca","--operation","--groups","--profile");
        Map<String,String> m=new HashMap<>();
        if (args.length!=10) throw new IllegalArgumentException("all five flags required");
        for(int i=0;i<args.length;i+=2)
            if(!keys.contains(args[i]) || m.put(args[i],args[i+1])!=null)
                throw new IllegalArgumentException("unknown or duplicate flag");
        int port;
        try { port=Integer.parseInt(m.get("--port")); }
        catch(Exception e) { throw new IllegalArgumentException("invalid port"); }
        if(port<1 || port>65535) throw new IllegalArgumentException("invalid port");
        String op=m.get("--operation"), groups=m.get("--groups"), profile=m.get("--profile");
        if(!op.matches("[a-f0-9]{32}")) throw new IllegalArgumentException("invalid operation ID");
        if(!Set.of("H,C","H","C").contains(groups)) throw new IllegalArgumentException("invalid groups");
        if(!Set.of("default","retry","narrow","guarded").contains(profile))
            throw new IllegalArgumentException("invalid profile");
        String ca=m.get("--ca");
        if(ca.isBlank() || ca.chars().anyMatch(c->c<32)) throw new IllegalArgumentException("invalid CA path");
        return new Config(port,Path.of(ca),op,groups.split(","),profile);
    }

    static byte[] payload(String envelope,String operation) {
        Object parsed=Json.parse(envelope);
        if(!(parsed instanceof Map<?,?> m) || m.size()!=1 || !(m.get("payload_b64") instanceof String b))
            throw new IllegalArgumentException("stdin must contain only payload_b64");
        byte[] bytes=Base64.getDecoder().decode(b);
        if(bytes.length==0 || bytes.length>4096) throw new IllegalArgumentException("payload must be 1..4096 bytes");
        String text;
        try { text=StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes)).toString(); }
        catch(CharacterCodingException e) { throw new IllegalArgumentException("payload must be UTF-8"); }
        Object body=Json.parse(text);
        if(!(body instanceof Map<?,?> object) || !operation.equals(object.get("operation_id")))
            throw new IllegalArgumentException("payload operation_id mismatch");
        return bytes;
    }

    static String[] named(String[] groups) {
        return Arrays.stream(groups).map(g->g.equals("H")?"X25519MLKEM768":"X25519").toArray(String[]::new);
    }
    static String[] nextGroups(String profile,String[] original) {
        return switch(profile) {
            case "retry" -> original.clone();
            case "narrow" -> new String[]{"C"};
            default -> null;
        };
    }

    static SSLContext context(Path ca) throws Exception {
        KeyStore store=KeyStore.getInstance(KeyStore.getDefaultType());
        store.load(null,null);
        try(InputStream in=Files.newInputStream(ca)) {
            var certs=CertificateFactory.getInstance("X.509").generateCertificates(in);
            if(certs.isEmpty()) throw new IllegalArgumentException("empty CA certificate file");
            int i=0;
            for(var cert:certs) store.setCertificateEntry("ca"+i++,cert);
        }
        TrustManagerFactory tm=TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        tm.init(store);
        SSLContext context=SSLContext.getInstance("TLSv1.3","SunJSSE");
        context.init(null,tm.getTrustManagers(),null);
        return context;
    }

    static String line(InputStream in) throws IOException {
        ByteArrayOutputStream b=new ByteArrayOutputStream();
        int previous=-1;
        while(b.size()<8192) {
            int c=in.read();
            if(c<0) throw new EOFException("incomplete HTTP headers");
            if(previous==13 && c==10) {
                byte[] bytes=b.toByteArray();
                return new String(bytes,0,bytes.length-1,StandardCharsets.US_ASCII);
            }
            if(c>127) throw new IOException("non-ASCII HTTP headers");
            b.write(c); previous=c;
        }
        throw new IOException("oversize HTTP header line");
    }

    static Map<String,Object> attempt(Config c,byte[] body,String[] groups,int index) throws Exception {
        // Setup failures are distinguished from failures on an attempted connection.
        SSLContext context=context(c.ca());
        Map<String,Object> result=new LinkedHashMap<>();
        result.put("index",index); result.put("groups",Arrays.asList(groups));
        result.put("configured_named_groups",Arrays.asList(named(groups)));
        result.put("status",null); result.put("error",null); result.put("tls_protocol",null);
        result.put("negotiated_group",null); result.put("local_port",null);
        Socket raw=new Socket(Proxy.NO_PROXY);
        ScheduledExecutorService timer=Executors.newSingleThreadScheduledExecutor();
        ScheduledFuture<?> deadline=timer.schedule(()->{try{raw.close();}catch(IOException ignored){}},5,TimeUnit.SECONDS);
        try(raw) {
            raw.connect(new InetSocketAddress(InetAddress.getByName("127.0.0.1"),c.port()),5000);
            result.put("local_port",raw.getLocalPort());
            try(SSLSocket tls=(SSLSocket)context.getSocketFactory().createSocket(raw,"localhost",c.port(),true)) {
                tls.setSoTimeout(5000);
                SSLParameters p=tls.getSSLParameters();
                p.setProtocols(new String[]{"TLSv1.3"}); p.setNamedGroups(named(groups));
                p.setEndpointIdentificationAlgorithm("HTTPS");
                p.setServerNames(List.of(new SNIHostName("localhost")));
                tls.setSSLParameters(p); tls.startHandshake();
                result.put("tls_protocol",tls.getSession().getProtocol());
                OutputStream out=tls.getOutputStream();
                String headers="POST /operations/"+c.operation()+" HTTP/1.1\r\nHost: localhost:"+c.port()
                    +"\r\nContent-Type: application/json\r\nContent-Length: "+body.length+"\r\nConnection: close\r\n\r\n";
                out.write(headers.getBytes(StandardCharsets.US_ASCII)); out.write(body); out.flush();
                InputStream in=tls.getInputStream();
                String status=line(in);
                if(!status.matches("HTTP/1\\.[01] [1-5][0-9]{2}( .*|)")) throw new IOException("invalid HTTP status");
                result.put("status",Integer.parseInt(status.substring(9,12)));
                Map<String,String> h=new HashMap<>();
                int size=status.length();
                for(String s=line(in);!s.isEmpty();s=line(in)) {
                    size+=s.length(); if(size>8192) throw new IOException("oversize HTTP headers");
                    int colon=s.indexOf(':');
                    if(colon<1 || h.put(s.substring(0,colon).toLowerCase(Locale.ROOT),s.substring(colon+1).trim())!=null)
                        throw new IOException("invalid or duplicate HTTP header");
                }
                String length=h.getOrDefault("content-length","");
                if(h.containsKey("transfer-encoding") || !length.matches("[0-9]{1,5}"))
                    throw new IOException("response requires fixed content length");
                int count=Integer.parseInt(length);
                if(count>65536 || in.readNBytes(count).length!=count) throw new IOException("incomplete/oversize response");
                // This one-request connection explicitly requested Connection: close.
                // Consume peer EOF before closing, including any TLS close_notify.
                if(in.read()!=-1) throw new IOException("unexpected bytes after response");
            }
        } catch(Exception e) { result.put("error",e.getClass().getSimpleName()+": "+e.getMessage()); }
        finally { deadline.cancel(false); timer.shutdownNow(); }
        return result;
    }

    static boolean success(Map<String,Object> a) {
        return a.get("error")==null && a.get("status") instanceof Integer n && n>=200 && n<300;
    }
    public static void main(String[] args) {
        Map<String,Object> result=new LinkedHashMap<>();
        result.put("stack","java-jsse"); result.put("runtime",System.getProperty("java.runtime.version"));
        result.put("profile",null); result.put("success",false); result.put("guard_blocked",false);
        List<Map<String,Object>> attempts=new ArrayList<>(); result.put("attempts",attempts);
        int exit=2;
        try {
            Config c=config(args); result.put("profile",c.profile());
            byte[] input=System.in.readNBytes(16385);
            if(input.length>16384) throw new IllegalArgumentException("stdin exceeds limit");
            byte[] body=payload(StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(input)).toString(),c.operation());
            if(c.profile().equals("guarded") && Arrays.asList(c.groups()).contains("C")) {
                result.put("guard_blocked",true); result.put("error","guarded requires H-only groups"); exit=1;
            } else {
                var first=attempt(c,body,c.groups(),1); attempts.add(first);
                String[] next=nextGroups(c.profile(),c.groups());
                if(!success(first) && next!=null) attempts.add(attempt(c,body,next,2));
                boolean ok=success(attempts.getLast()); result.put("success",ok); exit=ok?0:1;
            }
        } catch(Exception e) { result.put("error",e.getClass().getSimpleName()+": "+e.getMessage()); }
        System.out.println(Json.write(result)); System.exit(exit);
    }

    /** Bounded JSON parser avoids introducing a third-party TLS/HTTP dependency. */
    static final class Json {
        final String s; int i; int depth;
        Json(String s){this.s=s;}
        static Object parse(String s) {
            Json p=new Json(s); Object v=p.value(); p.ws();
            if(p.i!=s.length()) throw new IllegalArgumentException("trailing JSON data"); return v;
        }
        void ws(){while(i<s.length() && " \t\r\n".indexOf(s.charAt(i))>=0)i++;}
        char take(){if(i>=s.length())throw new IllegalArgumentException("incomplete JSON");return s.charAt(i++);}
        void expect(char c){if(take()!=c)throw new IllegalArgumentException("invalid JSON");}
        Object value(){
            ws(); if(++depth>32)throw new IllegalArgumentException("JSON nesting limit");
            try {
                if(i>=s.length())throw new IllegalArgumentException("empty JSON");
                char c=s.charAt(i);
                if(c=='"')return string();
                if(c=='{') {
                    i++; ws(); Map<String,Object> m=new LinkedHashMap<>();
                    if(i<s.length() && s.charAt(i)=='}'){i++;return m;}
                    do {ws();String key=string();ws();expect(':');Object v=value();
                        if(m.containsKey(key))throw new IllegalArgumentException("duplicate JSON key");m.put(key,v);ws();
                        char end=take();if(end=='}')return m;if(end!=',')throw new IllegalArgumentException("invalid JSON object");
                    }while(true);
                }
                if(c=='[') {
                    i++;ws();List<Object> a=new ArrayList<>();
                    if(i<s.length() && s.charAt(i)==']'){i++;return a;}
                    do {a.add(value());ws();char end=take();if(end==']')return a;
                        if(end!=',')throw new IllegalArgumentException("invalid JSON array");}while(true);
                }
                for(String literal:List.of("true","false","null"))if(s.startsWith(literal,i)) {
                    i+=literal.length();return literal.equals("null")?null:literal.equals("true");
                }
                var m=java.util.regex.Pattern.compile("-?(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?(?:[eE][+-]?[0-9]+)?").matcher(s);
                m.region(i,s.length());if(!m.lookingAt())throw new IllegalArgumentException("invalid JSON value");
                i=m.end();return new java.math.BigDecimal(m.group());
            }finally{depth--;}
        }
        String string(){
            expect('"');StringBuilder b=new StringBuilder();
            while(true){char c=take();if(c=='"')return b.toString();if(c<32)throw new IllegalArgumentException("JSON control character");
                if(c=='\\'){char e=take();switch(e){
                    case '"','\\','/' -> b.append(e);
                    case 'b' -> b.append('\b');case 'f' -> b.append('\f');case 'n' -> b.append('\n');
                    case 'r' -> b.append('\r');case 't' -> b.append('\t');
                    case 'u' -> {int n=0;for(int j=0;j<4;j++){int h="0123456789abcdefABCDEF".indexOf(take());if(h<0)throw new IllegalArgumentException("JSON Unicode escape");if(h>=16)h-=6;n=n*16+h;}b.append((char)n);}
                    default -> throw new IllegalArgumentException("JSON escape");
                }}else b.append(c);
            }
        }
        static String write(Object value){
            if(value==null)return "null";
            if(value instanceof String s){StringBuilder b=new StringBuilder("\"");for(char c:s.toCharArray()){
                if(c=='"' || c=='\\')b.append('\\').append(c);else if(c<32)b.append(String.format("\\u%04x",(int)c));else b.append(c);
            }return b.append('"').toString();}
            if(value instanceof Map<?,?> m){List<String> entries=new ArrayList<>();m.forEach((k,v)->entries.add(write(k.toString())+":"+write(v)));return "{"+String.join(",",entries)+"}";}
            if(value instanceof Collection<?> a)return "["+String.join(",",a.stream().map(Json::write).toList())+"]";
            return value.toString();
        }
    }
}
