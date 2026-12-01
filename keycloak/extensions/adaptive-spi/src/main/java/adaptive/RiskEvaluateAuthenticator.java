package adaptive;

import jakarta.ws.rs.core.Cookie;
import jakarta.ws.rs.core.HttpHeaders;
import java.util.Map;
import java.util.Optional;
import org.jboss.logging.Logger;
import org.keycloak.authentication.AuthenticationFlowContext;
import org.keycloak.authentication.Authenticator;
import org.keycloak.models.AuthenticatorConfigModel;
import org.keycloak.models.KeycloakSession;
import org.keycloak.models.RealmModel;
import org.keycloak.models.UserModel;
import org.keycloak.sessions.AuthenticationSessionModel;

/**
 * Évalue le risque de la connexion après le mot de passe et inscrit le niveau dans la session
 * d'authentification. Source « engine » : le moteur de risque décide ; « fixed » : niveau de la
 * configuration (essais du flux). Moteur injoignable, trop lent ou illisible : niveau HIGH
 * (dégradation sûre, ADR-004).
 */
public class RiskEvaluateAuthenticator implements Authenticator {

    private static final Logger LOG = Logger.getLogger(RiskEvaluateAuthenticator.class);
    private static final int MAX_COOKIE = 256;

    @Override
    public void authenticate(AuthenticationFlowContext context) {
        AuthenticatorConfigModel config = context.getAuthenticatorConfig();
        Map<String, String> settings = config == null ? Map.of() : config.getConfig();
        String source = settings.getOrDefault(RiskEvaluateAuthenticatorFactory.SOURCE, "engine").trim().toLowerCase();

        String remoteAddress = context.getConnection().getRemoteAddr();
        HttpHeaders headers = context.getHttpRequest().getHttpHeaders();
        String userAgent = headers.getHeaderString(HttpHeaders.USER_AGENT);

        RiskLevel level;
        String origin;
        int score = -1;
        boolean deviceKnown = false;
        if ("fixed".equals(source)) {
            level = RiskLevel.parse(settings.get(RiskEvaluateAuthenticatorFactory.LEVEL), RiskLevel.HIGH);
            origin = "fixed";
        } else {
            Optional<EngineClient.Verdict> verdict = EngineClient.evaluate(
                    context.getUser().getUsername(), remoteAddress, userAgent, deviceCookie(headers));
            level = verdict.map(EngineClient.Verdict::level).orElse(RiskLevel.HIGH);
            score = verdict.map(EngineClient.Verdict::score).orElse(-1);
            deviceKnown = verdict.map(EngineClient.Verdict::deviceKnown).orElse(false);
            origin = verdict.isPresent() ? "engine" : "fallback";
        }

        AuthenticationSessionModel session = context.getAuthenticationSession();
        session.setAuthNote(Notes.LEVEL, level.name());
        session.setAuthNote(Notes.SOURCE, origin);
        session.setAuthNote(Notes.SCORE, Integer.toString(score));
        session.setAuthNote(Notes.DEVICE_KNOWN, Boolean.toString(deviceKnown));
        LOG.infof("adaptive-spike evaluate user=%s ip=%s userAgentLength=%d level=%s source=%s score=%d",
                context.getUser().getId(), remoteAddress, userAgent == null ? 0 : userAgent.length(), level, origin, score);
        context.success();
    }

    /** La valeur vient du navigateur : bornée ici, validée par le moteur. */
    static String deviceCookie(HttpHeaders headers) {
        Cookie cookie = headers.getCookies().get(DeviceCookieAuthenticator.COOKIE);
        if (cookie == null || cookie.getValue() == null) {
            return null;
        }
        String value = cookie.getValue();
        return value.length() > MAX_COOKIE ? value.substring(0, MAX_COOKIE) : value;
    }

    @Override
    public void action(AuthenticationFlowContext context) {
    }

    @Override
    public boolean requiresUser() {
        return true;
    }

    @Override
    public boolean configuredFor(KeycloakSession session, RealmModel realm, UserModel user) {
        return true;
    }

    @Override
    public void setRequiredActions(KeycloakSession session, RealmModel realm, UserModel user) {
    }

    @Override
    public void close() {
    }
}
