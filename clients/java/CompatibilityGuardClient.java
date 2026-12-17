import java.util.*;

/** Optional original-policy allowlist guard for an independently declared study.
 * Existing Phase3Client profiles and historical evidence remain unchanged.
 */
public class CompatibilityGuardClient {
    static boolean supportedProfile(String profile) {
        return Set.of("default", "retry").contains(profile);
    }

    static boolean permits(String original, String[] proposal) {
        Set<String> canonical = Set.of("H", "C", "H,C");
        if (!canonical.contains(original) || !canonical.contains(String.join(",", proposal)))
            throw new IllegalArgumentException("invalid original policy or proposed groups");
        return new HashSet<>(List.of(original.split(","))).containsAll(List.of(proposal));
    }

    public static void main(String[] args) {
        Map<String,Object> result = new LinkedHashMap<>();
        result.put("stack", "java-jsse");
        result.put("runtime", System.getProperty("java.runtime.version"));
        result.put("profile", null);
        result.put("success", false);
        result.put("guard_blocked", false);
        result.put("attempts", List.of());
        int exit = 2;
        try {
            if (args.length != 12 || !args[0].equals("--original-groups"))
                throw new IllegalArgumentException("original groups and five client flags required");
            String[] clientArgs = Arrays.copyOfRange(args, 2, args.length);
            var config = Phase3Client.config(clientArgs);
            result.put("profile", config.profile());
            // These profiles retain identical offers on every retry. Profiles
            // that rewrite offers require a check at each proposal boundary.
            if (!supportedProfile(config.profile()))
                throw new IllegalArgumentException("compatibility guard supports default/retry only");
            if (permits(args[1], config.groups())) {
                Phase3Client.main(clientArgs);
                return;
            }
            result.put("guard_blocked", true);
            result.put("error", "proposal outside original allowed groups");
            exit = 1;
        } catch (IllegalArgumentException error) {
            result.put("error", error.getClass().getSimpleName() + ": " + error.getMessage());
        }
        System.out.println(Phase3Client.Json.write(result));
        System.exit(exit);
    }
}
