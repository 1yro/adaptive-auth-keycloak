package adaptive;

import org.keycloak.authentication.Authenticator;
import org.keycloak.models.KeycloakSession;

public class RequireSecondFactorAuthenticatorFactory extends BaseAuthenticatorFactory {

    public static final String ID = "adaptive-require-second-factor";

    @Override
    public String getId() {
        return ID;
    }

    @Override
    public String getDisplayType() {
        return "Adaptatif - exiger un second facteur existant";
    }

    @Override
    public String getHelpText() {
        return "Refuse la connexion si le compte n'a pas de second facteur, au lieu de lui en faire enrôler un.";
    }

    @Override
    public Authenticator create(KeycloakSession session) {
        return new RequireSecondFactorAuthenticator();
    }
}
