package adaptive;

import org.jboss.logging.Logger;
import org.keycloak.authentication.AuthenticationFlowContext;
import org.keycloak.authentication.AuthenticationFlowError;
import org.keycloak.authentication.Authenticator;
import org.keycloak.events.Errors;
import org.keycloak.models.KeycloakSession;
import org.keycloak.models.RealmModel;
import org.keycloak.models.UserModel;
import org.keycloak.models.credential.OTPCredentialModel;

/**
 * Refuse la connexion si le compte n'a aucun second facteur. Sans cette étape, l'étape OTP de
 * Keycloak proposerait d'en enrôler un en pleine connexion risquée : un attaquant qui connaît
 * le mot de passe s'enrôlerait lui-même (ADR-004).
 */
public class RequireSecondFactorAuthenticator implements Authenticator {

    private static final Logger LOG = Logger.getLogger(RequireSecondFactorAuthenticator.class);

    @Override
    public void authenticate(AuthenticationFlowContext context) {
        UserModel user = context.getUser();
        if (user.credentialManager().isConfiguredFor(OTPCredentialModel.TYPE)) {
            context.success();
            return;
        }
        LOG.infof("adaptive-spike no-second-factor user=%s : connexion refusée", user.getId());
        context.getEvent().user(user).error(Errors.ACCESS_DENIED);
        context.failure(AuthenticationFlowError.ACCESS_DENIED);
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
