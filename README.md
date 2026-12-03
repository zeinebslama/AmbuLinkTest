# ING-06 – API ambulances + PostgreSQL (Docker Compose)

## Démarrage

```bash
cp .env.example .env            # puis définir POSTGRES_PASSWORD
docker compose up -d --build
docker compose ps               # api et db doivent être "healthy"
```

Sauvegardes quotidiennes (dans `./backups`) : `docker compose --profile ops up -d`

## Essai rapide

```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/ambulances/AMB-001/positions \
     -H 'Content-Type: application/json' \
     -d '{"latitude": 35.8256, "longitude": 10.6360, "speed_kmh": 62, "status": "on_mission"}'
curl http://localhost:8000/ambulances
curl http://localhost:8000/ambulances/AMB-001
```

Documentation interactive : http://localhost:8000/docs — métriques Prometheus : http://localhost:8000/metrics

## Choix techniques

| Élément | Choix | Raison |
| --- | --- | --- |
| Réseau | `backend` interne, base sans port publié | La base n'est joignable que par l'API |
| Démarrage | `depends_on: service_healthy` + healthchecks | L'API attend que PostgreSQL accepte les connexions |
| Secrets | `.env` (hors dépôt), mot de passe obligatoire | Échec explicite si absent |
| Conteneur API | utilisateur non-root, système de fichiers en lecture seule, limites CPU/mémoire | Surface d'attaque réduite |
| Logs | rotation 3 × 10 Mo | Le disque ne se remplit pas |
| Persistance | volume nommé `db_data` | Données conservées entre redémarrages |

Restauration d'une sauvegarde :
`docker compose exec -T db pg_restore -U ambulance_app -d ambulances --clean < backups/<fichier>.dump`