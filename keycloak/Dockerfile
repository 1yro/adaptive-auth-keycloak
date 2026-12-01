# Keycloak 26.8.2 avec les extensions du projet. Le JAR est compilé en JDK 21 dans un conteneur :
# aucun JDK ni Maven n'est requis sur la machine.
FROM maven:3.9-eclipse-temurin-21@sha256:99e61abcff91a9b1333463bd8451fb18495d6eba9250ac66a338b518f8278320 AS build
WORKDIR /build
COPY extensions/adaptive-spi/pom.xml .
RUN mvn --batch-mode --quiet dependency:resolve
COPY extensions/adaptive-spi/src ./src
RUN mvn --batch-mode --quiet package

FROM quay.io/keycloak/keycloak:26.8.2@sha256:7e66a96e4739239070aeaf72e4c5decf0f7f682cfc725b9f7ea2b336eaba38b3
COPY --from=build --chown=keycloak:keycloak --chmod=644 /build/target/adaptive-spi-0.1.0.jar /opt/keycloak/providers/adaptive-spi.jar
