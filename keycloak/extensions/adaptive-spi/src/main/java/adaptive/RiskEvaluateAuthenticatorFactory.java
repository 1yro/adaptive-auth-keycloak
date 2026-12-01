package adaptive;

import java.util.List;
import org.keycloak.authentication.Authenticator;
import org.keycloak.models.KeycloakSession;
import org.keycloak.provider.ProviderConfigProperty;

public class RiskEvaluateAuthenticatorFactory extends BaseAuthenticatorFactory {

    public static final String ID = "adaptive-risk-evaluate";
    public static final String SOURCE = "source";
    public static final String LEVEL = "level";

    private static final List<ProviderConfigProperty> PROPERTIES = List.of(
            new ProviderConfigProperty(SOURCE, "Source du niveau",
                    "engine : le moteur de risque décide (moteur injoignable : élevé). fixed : niveau ci-dessous, pour les essais.",
                    ProviderConfigProperty.STRING_TYPE, "engine"),
            new ProviderConfigProperty(LEVEL, "Niveau (source fixed)",
                    "low, moderate, high ou critical. Ignoré avec la source engine.",
                    ProviderConfigProperty.STRING_TYPE, "high"));

    @Override
    public String getId() {
        return ID;
    }

    @Override
    public String getDisplayType() {
        return "Adaptatif - évaluation du risque";
    }

    @Override
    public String getHelpText() {
        return "Demande un niveau de risque au moteur et l'inscrit dans la session d'authentification.";
    }

    @Override
    public List<ProviderConfigProperty> getConfigProperties() {
        return PROPERTIES;
    }

    @Override
    public Authenticator create(KeycloakSession session) {
        return new RiskEvaluateAuthenticator();
    }
}
