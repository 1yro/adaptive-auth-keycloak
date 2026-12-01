package adaptive;

/** Noms des notes d'authentification et des attributs de requête partagés entre les étapes. */
final class Notes {

    /** Niveau décidé (low, moderate, high, critical). */
    static final String LEVEL = RiskLevel.AUTH_NOTE;
    /** Origine du niveau : engine, fixed ou fallback (moteur injoignable ou réponse invalide). */
    static final String SOURCE = "adaptive.risk.source";
    static final String SCORE = "adaptive.risk.score";
    /** « true » si le moteur reconnaît l'appareil (signal S1 non déclenché). */
    static final String DEVICE_KNOWN = "adaptive.device.known";
    /**
     * Attribut de la session Keycloak (durée d'une requête) : jeton d'appareil à enregistrer au
     * succès de la connexion. Chaîne vide : ne pas mémoriser l'appareil.
     */
    static final String DEVICE_ATTRIBUTE = "adaptive.device.token";

    private Notes() {
    }
}
