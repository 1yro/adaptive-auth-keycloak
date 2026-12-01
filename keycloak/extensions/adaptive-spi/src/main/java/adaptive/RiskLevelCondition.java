package adaptive;

import java.util.Arrays;
import java.util.Objects;
import org.keycloak.authentication.AuthenticationFlowContext;
import org.keycloak.authentication.authenticators.conditional.ConditionalAuthenticator;
import org.keycloak.models.AuthenticatorConfigModel;
import org.keycloak.models.KeycloakSession;
import org.keycloak.models.RealmModel;
import org.keycloak.models.UserModel;

/** Vraie quand le niveau inscrit par l'évaluation figure dans la liste configurée. */
public class RiskLevelCondition implements ConditionalAuthenticator {

    @Override
    public boolean matchCondition(AuthenticationFlowContext context) {
        AuthenticatorConfigModel config = context.getAuthenticatorConfig();
        String wanted = config == null ? "" : config.getConfig().getOrDefault(RiskLevelConditionFactory.LEVELS, "");
        // Note absente (évaluation sautée par erreur de flux) : HIGH, dégradation sûre.
        RiskLevel current = RiskLevel.parse(context.getAuthenticationSession().getAuthNote(RiskLevel.AUTH_NOTE), RiskLevel.HIGH);
        return Arrays.stream(wanted.split(","))
                .map(text -> RiskLevel.parse(text, null))
                .filter(Objects::nonNull)
                .anyMatch(current::equals);
    }

    @Override
    public void action(AuthenticationFlowContext context) {
    }

    @Override
    public boolean requiresUser() {
        return true;
    }

    @Override
    public void setRequiredActions(KeycloakSession session, RealmModel realm, UserModel user) {
    }

    @Override
    public void close() {
    }
}
