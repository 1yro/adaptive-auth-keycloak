package adaptive;

import org.keycloak.authentication.Authenticator;
import org.keycloak.models.KeycloakSession;

public class DeviceCookieAuthenticatorFactory extends BaseAuthenticatorFactory {

    public static final String ID = "adaptive-device-cookie";

    @Override
    public String getId() {
        return ID;
    }

    @Override
    public String getDisplayType() {
        return "Adaptatif - cookie d'appareil";
    }

    @Override
    public String getHelpText() {
        return "Pose un cookie d'appareil aléatoire une fois l'authentification terminée.";
    }

    @Override
    public Authenticator create(KeycloakSession session) {
        return new DeviceCookieAuthenticator();
    }
}
