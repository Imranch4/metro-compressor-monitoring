-- Tables du projet. Lu une seule fois, à la création de la base.
-- Les dates du jeu de données n'indiquent pas de fuseau horaire : on les range en UTC.

CREATE EXTENSION IF NOT EXISTS timescaledb;

-- Une ligne par mesure reçue. La clé primaire empêche de compter une mesure deux fois.
CREATE TABLE mesures (
    train            text             NOT NULL,
    ts               timestamptz      NOT NULL, -- date de la mesure
    tp2              double precision NOT NULL,
    tp3              double precision NOT NULL,
    h1               double precision NOT NULL,
    dv_pressure      double precision NOT NULL,
    reservoirs       double precision NOT NULL,
    oil_temperature  double precision NOT NULL,
    motor_current    double precision NOT NULL,
    comp             smallint         NOT NULL,
    dv_eletric       smallint         NOT NULL,
    towers           smallint         NOT NULL,
    mpg              smallint         NOT NULL,
    lps              smallint         NOT NULL,
    pressure_switch  smallint         NOT NULL,
    oil_level        smallint         NOT NULL,
    caudal_impulses  smallint         NOT NULL,
    emis_le          timestamptz      NOT NULL, -- envoi dans Kafka
    ecrit_le         timestamptz      NOT NULL DEFAULT clock_timestamp(), -- arrivée dans la base
    PRIMARY KEY (train, ts)
);
-- Hypertable : TimescaleDB range la table en morceaux de 7 jours, pour lire vite une période.
SELECT create_hypertable('mesures', by_range('ts', INTERVAL '7 days'));

-- Le résultat de chaque méthode, écrit seulement quand il change. statut : ok, attente (reprise) ou indisponible (valeurs figées).
CREATE TABLE scores (
    train    text             NOT NULL,
    methode  text             NOT NULL,
    ts       timestamptz      NOT NULL,
    score    double precision,
    seuil    double precision,
    statut   text             NOT NULL CHECK (statut IN ('ok', 'attente', 'indisponible')),
    PRIMARY KEY (train, methode, ts)
);
SELECT create_hypertable('scores', by_range('ts', INTERVAL '7 days'));

-- Une ligne par alerte, donc par déplacement de l'équipe.
CREATE TABLE alertes (
    train    text             NOT NULL,
    methode  text             NOT NULL,
    ts       timestamptz      NOT NULL, -- date de la mesure qui déclenche l'alerte
    score    double precision NOT NULL,
    seuil    double precision NOT NULL,
    capteurs jsonb            NOT NULL DEFAULT '{}', -- capteurs responsables
    emis_le  timestamptz      NOT NULL,
    ecrit_le timestamptz      NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (train, methode, ts)
);

-- Chaque heure finie, résumée en 15 nombres (voir src/resume_heure.py). C'est la mémoire longue
-- des méthodes, qui comparent aux 28 derniers jours.
CREATE TABLE heures (
    train   text               NOT NULL,
    heure   timestamptz        NOT NULL,
    valeurs double precision[] NOT NULL,
    PRIMARY KEY (train, heure)
);

-- Les messages illisibles ou impossibles. Ils ne bloquent pas la suite, et rien ne disparaît en silence.
CREATE TABLE refus (
    sujet     text        NOT NULL,
    partition int         NOT NULL,
    numero    bigint      NOT NULL, -- numéro du message dans Kafka
    raison    text        NOT NULL,
    contenu   text        NOT NULL,
    recu_le   timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (sujet, partition, numero)
);

-- Le marque-page du service de calcul : prochain message à lire dans Kafka, et mémoire
-- des méthodes. Écrit dans la même transaction que les mesures : tout passe, ou rien.
CREATE TABLE reprise (
    sujet            text   NOT NULL,
    partition        int    NOT NULL,
    prochain_message bigint NOT NULL,
    etat             jsonb  NOT NULL DEFAULT '{}',
    PRIMARY KEY (sujet, partition)
);
