import java.util.*;

/** Offline allowlist checks for the separate compatibility-policy lane. */
public class CompatibilityGuardClientTest {
    static int checked;
    static void check(boolean value) {
        checked++;
        if (!value) throw new AssertionError();
    }
    static void rejects(Runnable action) {
        checked++;
        try { action.run(); }
        catch (IllegalArgumentException expected) { return; }
        throw new AssertionError("invalid policy accepted");
    }
    public static void main(String[] args) {
        for (String policy : List.of("H", "C", "H,C")) {
            for (String proposal : List.of("H", "C", "H,C")) {
                boolean expected = new HashSet<>(List.of(policy.split(",")))
                    .containsAll(List.of(proposal.split(",")));
                check(CompatibilityGuardClient.permits(policy, proposal.split(",")) == expected);
            }
        }
        for (String invalid : List.of("", "C,H", "H,H", "H,C,C", "H, C", "H\r\n", "unknown"))
            rejects(() -> CompatibilityGuardClient.permits(invalid, new String[]{"H"}));
        for (String[] invalid : List.of(new String[]{}, new String[]{"H", "H"}, new String[]{"unknown"}))
            rejects(() -> CompatibilityGuardClient.permits("H,C", invalid));
        check(CompatibilityGuardClient.supportedProfile("default"));
        check(CompatibilityGuardClient.supportedProfile("retry"));
        check(!CompatibilityGuardClient.supportedProfile("narrow"));
        check(!CompatibilityGuardClient.supportedProfile("guarded"));
        System.out.println("Compatibility guard assertions: " + checked);
    }
}
