package adaptive;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.keycloak.Config;
import org.keycloak.events.EventListenerProvider;
import org.keycloak.events.EventListenerProviderFactory;
import org.keycloak.models.KeycloakSession;
import org.keycloak.models.KeycloakSessionFactory;

public class AdaptiveEventListenerFactory implements EventListenerProviderFactory {

    public static final String ID = "adaptive-events";

    /** Un seul fil et une file bornée : au-delà, les événements en trop sont abandonnés. */
    private static final ExecutorService EXECUTOR = new ThreadPoolExecutor(
            1, 1, 0L, TimeUnit.MILLISECONDS, new ArrayBlockingQueue<>(256),
            task -> {
                Thread thread = new Thread(task, "adaptive-events");
                thread.setDaemon(true);
                return thread;
            },
            new ThreadPoolExecutor.DiscardPolicy());

    @Override
    public EventListenerProvider create(KeycloakSession session) {
        return new AdaptiveEventListener(session, EXECUTOR);
    }

    @Override
    public void init(Config.Scope config) {
    }

    @Override
    public void postInit(KeycloakSessionFactory factory) {
    }

    @Override
    public void close() {
        EXECUTOR.shutdown();
    }

    @Override
    public String getId() {
        return ID;
    }
}
