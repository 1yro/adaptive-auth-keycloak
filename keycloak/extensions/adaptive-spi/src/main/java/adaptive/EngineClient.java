package adaptive;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpRequest.BodyPublishers;
import java.net.http.HttpResponse;
import java.net.http.HttpResponse.BodyHandlers;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.jboss.logging.Logger;
import org.keycloak.util.JsonSerialization;

/**
 * Client HTTP du moteur de risque. Toute erreur (réseau, délai, statut, réponse illisible) donne
 * une réponse vide : l'appelant applique alors la dégradation sûre (niveau élevé).
 * Configuration par l'environnement du conteneur, jamais par les flux : RISK_ENGINE_URL,
 * RISK_SERVICE_TOKEN, RISK_ENGINE_TIMEOUT_MS (500 par défaut).
 */
final class EngineClient {

    private static final Logger LOG = Logger.getLogger(EngineClient.class);
    private static final int MAX_FIELD = 2048;
    private static final HttpClient HTTP = HttpClient.newBuilder().connectTimeout(Duration.ofMillis(300)).build();
    private static final URI BASE = baseUri(System.getenv("RISK_ENGINE_URL"));
    private static final String TOKEN = System.getenv("RISK_SERVICE_TOKEN");
    private static final Duration TIMEOUT = Duration.ofMillis(timeoutMillis(System.getenv("RISK_ENGINE_TIMEOUT_MS")));

    /** Décision du moteur, réduite à ce que le flux utilise. */
    record Verdict(RiskLevel level, int score, boolean deviceKnown, List<String> fired) {
    }

    private EngineClient() {
    }

    static boolean configured() {
        return BASE != null && TOKEN != null && !TOKEN.isBlank();
    }

    static Optional<Verdict> evaluate(String username, String ip, String userAgent, String deviceToken) {
        if (!configured()) {
            LOG.warn("adaptive-spike engine non configuré : niveau élevé par défaut");
            return Optional.empty();
        }
        Map<String, Object> body = payload(username, ip, userAgent, deviceToken);
        try {
            HttpResponse<String> reply = HTTP.send(request("/v1/evaluate", body, TIMEOUT), BodyHandlers.ofString());
            if (reply.statusCode() != 200) {
                LOG.warnf("adaptive-spike engine statut inattendu : %d", reply.statusCode());
                return Optional.empty();
            }
            return Optional.ofNullable(parse(reply.body()));
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return Optional.empty();
        } catch (IOException | RuntimeException failure) {
            LOG.warnf("adaptive-spike engine injoignable ou illisible : %s", failure.getClass().getSimpleName());
            return Optional.empty();
        }
    }

    /** Envoie un événement de connexion (bloquant : à appeler hors du fil de la requête). */
    static void sendEvent(String type, String username, String ip, String userAgent, String deviceToken) {
        if (!configured()) {
            return;
        }
        Map<String, Object> body = payload(username, ip, userAgent, deviceToken);
        body.put("type", type);
        try {
            HttpResponse<String> reply = HTTP.send(request("/v1/events", body, Duration.ofSeconds(2)), BodyHandlers.ofString());
            if (reply.statusCode() != 202) {
                LOG.warnf("adaptive-spike engine événement refusé : statut %d", reply.statusCode());
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } catch (IOException | RuntimeException failure) {
            LOG.warnf("adaptive-spike engine événement perdu : %s", failure.getClass().getSimpleName());
        }
    }

    private static HttpRequest request(String path, Map<String, Object> body, Duration timeout) throws IOException {
        return HttpRequest.newBuilder(BASE.resolve(path))
                .timeout(timeout)
                .header("Authorization", "Bearer " + TOKEN)
                .header("Content-Type", "application/json")
                .POST(BodyPublishers.ofString(JsonSerialization.writeValueAsString(body)))
                .build();
    }

    private static Map<String, Object> payload(String username, String ip, String userAgent, String deviceToken) {
        Map<String, Object> body = new LinkedHashMap<>();
        put(body, "username", username);
        put(body, "ip", ip);
        put(body, "user_agent", userAgent);
        put(body, "device_token", deviceToken);
        return body;
    }

    private static void put(Map<String, Object> body, String key, String value) {
        if (value != null && !value.isEmpty()) {
            body.put(key, value.length() > MAX_FIELD ? value.substring(0, MAX_FIELD) : value);
        }
    }

    private static Verdict parse(String text) throws IOException {
        Map<?, ?> reply = JsonSerialization.readValue(text, Map.class);
        RiskLevel level = RiskLevel.parse(reply.get("level") instanceof String s ? s : null, null);
        if (level == null || !(reply.get("score") instanceof Number score) || !(reply.get("signals") instanceof List<?> signals)) {
            LOG.warn("adaptive-spike engine réponse invalide");
            return null;
        }
        List<String> fired = signals.stream()
                .filter(Map.class::isInstance)
                .map(Map.class::cast)
                .filter(signal -> Boolean.TRUE.equals(signal.get("fired")))
                .map(signal -> String.valueOf(signal.get("id")))
                .toList();
        return new Verdict(level, score.intValue(), !fired.contains("S1"), fired);
    }

    private static URI baseUri(String text) {
        String value = text == null || text.isBlank() ? "http://risk-engine:8000" : text.trim();
        if (!value.startsWith("http://") && !value.startsWith("https://")) {
            return null;
        }
        return URI.create(value.endsWith("/") ? value : value + "/");
    }

    private static long timeoutMillis(String text) {
        try {
            long value = Long.parseLong(text == null ? "500" : text.trim());
            return Math.max(50, Math.min(5000, value));
        } catch (NumberFormatException invalid) {
            return 500;
        }
    }
}
