# Hypnose Audio API

API Flask qui assemble des scripts d'hypnose en MP3 avec pauses réelles.

## Déploiement Railway

1. Push ce dossier sur GitHub
2. Railway → New Project → Deploy from GitHub
3. Ajouter la variable d'environnement : API_SECRET=une_clé_secrète
4. L'URL Railway est ton endpoint Make

## Utilisation

POST /generate
Header: X-API-Key: ta_clé_secrète
Body JSON:
{
  "script": "Installe-toi confortablement.|4\nFerme les yeux.|8",
  "elevenlabs_key": "ta_clé_el",
  "voice_id": "21m00Tcm4TlvDq8ikWAM",
  "stability": 0.85,
  "speed": 0.8
}

Retourne: audio/mpeg (MP3)
