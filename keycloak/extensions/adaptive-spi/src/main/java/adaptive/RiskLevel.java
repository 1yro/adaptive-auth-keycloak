package adaptive;

import java.util.Locale;

/** Niveaux de risque, du plus faible au plus élevé. */
public enum RiskLevel {
    LOW, MODERATE, HIGH, CRITICAL;

    /** Note d'authentification qui porte le niveau d'une étape à l'autre du flux. */
    public static final String AUTH_NOTE = "adaptive.risk.level";

    /** Valeur inconnue ou absente : {@code fallback} (jamais une exception). */
    public static RiskLevel parse(String text, RiskLevel fallback) {
        if (text == null) {
            return fallback;
        }
        try {
            return valueOf(text.trim().toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException unknown) {
            return fallback;
        }
    }
}
