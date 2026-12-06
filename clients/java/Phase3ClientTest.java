import java.nio.charset.StandardCharsets;
import java.util.*;

/** Offline contract tests. No connection or retry campaign is executed here. */
public class Phase3ClientTest {
    static int checked;
    static void check(boolean b) { checked++; if (!b) throw new AssertionError(); }
    static void rejects(Runnable r) {
        checked++;
        try { r.run(); } catch (IllegalArgumentException expected) { return; }
        throw new AssertionError("unsafe input accepted");
    }
    public static void main(String[] args) throws Exception {
        String id = "a".repeat(32);
        String[] good = {"--port","4433","--ca","ca.pem","--operation",id,
                         "--groups","H,C","--profile","retry"};
        var c = Phase3Client.config(good);
        check(c.port()==4433);
        check(Arrays.equals(c.groups(),new String[]{"H","C"}));
        for (String bad : List.of("0","65536","-1","localhost:4433")) {
            String[] a=good.clone(); a[1]=bad; rejects(()->Phase3Client.config(a));
        }
        for (String bad : List.of("H,H","C,H","H,C,X","","X25519")) {
            String[] a=good.clone(); a[7]=bad; rejects(()->Phase3Client.config(a));
        }
        String[] bad=good.clone(); bad[5]="\r\nInjected"; rejects(()->Phase3Client.config(bad));
        rejects(()->Phase3Client.config(new String[]{"--port","4433"}));
        String payload="{\"operation_id\":\""+id+"\",\"amount\":1}";
        String envelope="{\"payload_b64\":\""+Base64.getEncoder().encodeToString(payload.getBytes(StandardCharsets.UTF_8))+"\"}";
        check(Arrays.equals(Phase3Client.payload(envelope,id),payload.getBytes(StandardCharsets.UTF_8)));
        rejects(()->Phase3Client.payload(envelope,"b".repeat(32)));
        rejects(()->Phase3Client.payload("{\"payload_b64\":\"!!!\"}",id));
        rejects(()->Phase3Client.payload("{\"payload_b64\":\"e30=\",\"payload_b64\":\"e30=\"}",id));
        rejects(()->Phase3Client.payload("{\"payload_b64\":\"e30=\"} garbage",id));
        String invalidEscape="{\""+"\\u0"+"０6f"+"peration_id\":\""+id+"\"}";
        String invalidEncoded=Base64.getEncoder().encodeToString(invalidEscape.getBytes(StandardCharsets.UTF_8));
        rejects(()->Phase3Client.payload("{\"payload_b64\":\""+invalidEncoded+"\"}",id));
        for (String malformed : List.of("{\"x\":01}","{\"x\":true false}","[1,]","{\"x\":\"bad\nline\"}")) {
            String encoded=Base64.getEncoder().encodeToString(malformed.getBytes(StandardCharsets.UTF_8));
            rejects(()->Phase3Client.payload("{\"payload_b64\":\""+encoded+"\"}",id));
        }
        check(Phase3Client.nextGroups("retry",new String[]{"H","C"})[0].equals("H"));
        check(Arrays.equals(Phase3Client.nextGroups("narrow",new String[]{"H","C"}),new String[]{"C"}));
        check(Phase3Client.nextGroups("default",new String[]{"H","C"})==null);
        check(Phase3Client.nextGroups("guarded",new String[]{"H","C"})==null);
        check(Phase3Client.nextGroups("guarded",new String[]{"C"})==null);
        check(Arrays.equals(Phase3Client.named(new String[]{"H","C"}),new String[]{"X25519MLKEM768","X25519"}));
        System.out.println("PASS "+checked+" offline contract assertions");
    }
}
