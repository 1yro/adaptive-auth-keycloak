package adaptive;

import jakarta.ws.rs.core.HttpHeaders;
import java.util.concurrent.ExecutorService;
import org.jboss.logging.Logger;
import org.keycloak.events.Event;
import org.keycloak.events.EventListenerProvider;
import org.keycloak.events.EventType;
import org.keycloak.events.admin.AdminEvent;
import org.keycloak.models.KeycloakSession;

/**
 * Journalise les événements et alimente l'historique du moteur de risque :
 * LOGIN_ERROR => échec ; LOGIN => connexion réussie (authentification complète, actions requises
 * comprises). L'envoi est asynchrone et sans effet sur la connexion : un moteur lent ou arrêté
 * perd l'événement, jamais la connexion. Aucun secret n'est journalisé.
 */
public class AdaptiveEventListener implements EventListenerProvider {

    private static final Logger LOG = Logger.getLogger(AdaptiveEventListener.class);

    private final KeycloakSession session;
    private final ExecutorService executor;

    AdaptiveEventListener(KeycloakSession session, ExecutorService executor) {
        this.session = session;
        this.executor = executor;
    }

    @Override
    public void onEvent(Event event) {
        LOG.infof("adaptive-spike event type=%s client=%s user=%s ip=%s error=%s",
                event.getType(), event.getClientId(), event.getUserId(), event.getIpAddress(), event.getError());
        try {
            forward(event);
        } catch (RuntimeException failure) {
            LOG.warnf("adaptive-spike événement non transmis : %s", failure.getClass().getSimpleName());
        }
    }

    private void forward(Event event) {
        String type;
        if (event.getType() == EventType.LOGIN_ERROR) {
            type = "failure";
        } else if (event.getType() == EventType.LOGIN) {
            type = "success";
        } else {
            return;
        }
        String username = event.getDetails() == null ? null : event.getDetails().get("username");
        if ("success".equals(type) && (username == null || username.isBlank())) {
            LOG.warn("adaptive-spike succès sans nom de compte : non transmis");
            return;
        }
        String ip = event.getIpAddress();
        String userAgent = userAgent();
        String deviceToken = "success".equals(type) && session.getAttribute(Notes.DEVICE_ATTRIBUTE) instanceof String value
                && !value.isEmpty() ? value : null;
        executor.execute(() -> EngineClient.sendEvent(type, username, ip, userAgent, deviceToken));
    }

    private String userAgent() {
        if (session.getContext() == null || session.getContext().getRequestHeaders() == null) {
            return null;
        }
        return session.getContext().getRequestHeaders().getHeaderString(HttpHeaders.USER_AGENT);
    }

    @Override
    public void onEvent(AdminEvent event, boolean includeRepresentation) {
    }

    @Override
    public void close() {
    }
}
