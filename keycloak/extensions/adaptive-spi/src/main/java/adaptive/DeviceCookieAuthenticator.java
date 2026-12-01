package adaptive;

import jakarta.ws.rs.core.NewCookie;
import java.security.SecureRandom;
import java.util.Base64;
import java.util.regex.Pattern;
import org.jboss.logging.Logger;
import org.keycloak.authentication.AuthenticationFlowContext;
import org.keycloak.authentication.Authenticator;
import org.keycloak.models.KeycloakSession;
import org.keycloak.models.RealmModel;
import org.keycloak.models.UserModel;

/**
 * Dernière étape du flux : gère le cookie d'appareil, seulement après le second facteur éventuel.
 *
 * <ul>
 *   <li>Niveau faible ou modéré : l'appareil est mémorisé (cookie réutilisé s'il est déjà connu,
 *       sinon nouveau jeton aléatoire).</li>
 *   <li>Niveau élevé : pas de cookie, appareil non mémorisé (ADR-004).</li>
 * </ul>
 *
 * Le jeton n'est jamais enregistré ici : le cookie seul ne vaut rien. Il est transmis à l'écouteur
 * d'événements (attribut de requête) qui l'enregistre auprès du moteur quand la connexion réussit
 * vraiment, c'est-à-dire après les éventuelles actions requises.
 */
public class DeviceCookieAuthenticator implements Authenticator {

    static final String COOKIE = "ADAPTIVE_DEVICE";
    private static final Logger LOG = Logger.getLogger(DeviceCookieAuthenticator.class);
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Pattern FORMAT = Pattern.compile("^[A-Za-z0-9_-]{16,128}$");
    private static final int TEN_DAYS = 10 * 24 * 60 * 60;

    @Override
    public void authenticate(AuthenticationFlowContext context) {
        RiskLevel level = RiskLevel.parse(context.getAuthenticationSession().getAuthNote(Notes.LEVEL), RiskLevel.HIGH);
        KeycloakSession session = context.getSession();

        if (level == RiskLevel.HIGH || level == RiskLevel.CRITICAL) {
            session.setAttribute(Notes.DEVICE_ATTRIBUTE, "");
            LOG.infof("adaptive-spike device-cookie user=%s level=%s : appareil non mémorisé", context.getUser().getId(), level);
            context.success();
            return;
        }

        boolean known = Boolean.parseBoolean(context.getAuthenticationSession().getAuthNote(Notes.DEVICE_KNOWN));
        String incoming = RiskEvaluateAuthenticator.deviceCookie(context.getHttpRequest().getHttpHeaders());
        String token = known && incoming != null && FORMAT.matcher(incoming).matches() ? incoming : newToken();

        NewCookie cookie = new NewCookie.Builder(COOKIE)
                .value(token)
                .path("/realms/" + context.getRealm().getName() + "/")
                .maxAge(TEN_DAYS)
                .secure(true)
                .httpOnly(true)
                .sameSite(NewCookie.SameSite.LAX)
                .build();
        session.getContext().getHttpResponse().setCookieIfAbsent(cookie);
        session.setAttribute(Notes.DEVICE_ATTRIBUTE, token);
        LOG.infof("adaptive-spike device-cookie user=%s level=%s reused=%s", context.getUser().getId(), level, known);
        context.success();
    }

    private static String newToken() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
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
