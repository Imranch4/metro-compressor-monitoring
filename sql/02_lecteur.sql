-- Compte utilisé par Grafana : il peut lire les tables, jamais les modifier.
-- Le mot de passe vient du fichier .env, il n'est pas écrit ici.
\getenv mot_de_passe LECTEUR_PASSWORD
CREATE ROLE lecteur LOGIN PASSWORD :'mot_de_passe';
GRANT USAGE ON SCHEMA public TO lecteur;
GRANT SELECT ON mesures, scores, alertes, heures, refus TO lecteur;
