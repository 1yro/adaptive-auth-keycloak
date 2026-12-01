package adaptive;

import java.util.List;
import org.keycloak.Config;
import org.keycloak.authentication.authenticators.conditional.ConditionalAuthenticator;
import org.keycloak.authentication.authenticators.conditional.ConditionalAuthenticatorFactory;
import org.keycloak.models.AuthenticationExecutionModel.Requirement;
import org.keycloak.models.KeycloakSessionFactory;
import org.keycloak.provider.ProviderConfigProperty;

public class RiskLevelConditionFactory implements ConditionalAuthenticatorFactory {

    public static final String ID = "adaptive-condition-risk-level";
    public static final String LEVELS = "levels";

    private static final RiskLevelCondition SINGLETON = new RiskLevelCondition();
    private static final Requirement[] CHOICES = {Requirement.REQUIRED, Requirement.DISABLED};
    private static final List<ProviderConfigProperty> PROPERTIES = List.of(new ProviderConfigProperty(
            LEVELS, "Niveaux", "Liste séparée par des virgules, par exemple : moderate,high",
            ProviderConfigProperty.STRING_TYPE, "high"));

    @Override
    public ConditionalAuthenticator getSingleton() {
        return SINGLETON;
    }

    @Override
    public String getId() {
        return ID;
    }

    @Override
    public String getDisplayType() {
        return "Condition - niveau de risque";
    }

    @Override
    public String getHelpText() {
        return "Vraie si le niveau de risque de la connexion figure dans la liste.";
    }

    @Override
    public boolean isConfigurable() {
        return true;
    }

    @Override
    public Requirement[] getRequirementChoices() {
        return CHOICES;
    }

    @Override
    public boolean isUserSetupAllowed() {
        return false;
    }

    @Override
    public List<ProviderConfigProperty> getConfigProperties() {
        return PROPERTIES;
    }

    @Override
    public void init(Config.Scope config) {
    }

    @Override
    public void postInit(KeycloakSessionFactory factory) {
    }

    @Override
    public void close() {
    }
}
