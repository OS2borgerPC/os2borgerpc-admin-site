# Kørsel af tests

Docker-imaget anvender en midlertidig patch af `django-xmlrpc==0.1.8` til
Python 3.12. Patchen ligger i `docker/patches/django-xmlrpc-python312.patch`
og tilpasses kun dets brug af fjernede Python-API'er. Fjern patchfilen,
patch-trinnet i Dockerfile og systempakken `patch`, når `django-xmlrpc`
udfases.

## Kort version

```bash
docker compose up -d os2borgerpc-admin
docker exec bpc_admin_site_django python manage.py test
```

## Hvad der faktisk kræves

Testene starter **ikke** webserveren (gunicorn på :9999/:8080) og bruger den
ikke. Django's test runner rejser i stedet selv en midlertidig testdatabase
(`test_bpc`), kører alle migrationer i den, kører testene og sletter den til
sidst. Hvis testdatabasen allerede findes, kan test runneren tilbyde at slette
den; kontrollér først, at den ikke bruges af andre.

Der er derfor to krav:

1. **En database skal køre.** `settings.py` er hardkodet til PostgreSQL - der er
   ingen SQLite-fallback. I dev-opsætningen er det containeren
   `bpc_admin_site_db`. DB-brugeren skal kunne oprette en database (test runner
   laver `test_<DB_NAME>`).
2. **Et Django-miljø at køre `manage.py test` i** - med afhængighederne
   installeret og adgang til databasen. Nemmest er web-containeren
   (`bpc_admin_site_django`): den *kører* ganske vist, men testene bruger kun
   dens Python-miljø, ikke dens gunicorn.

`docker exec` kræver, at containeren kører, så start den om nødvendigt først
med `docker compose up -d os2borgerpc-admin` (den trækker `db` med op).

## Nyttige varianter

```bash
# Kun sikkerheds-regressionstestene, udførligt:
docker exec bpc_admin_site_django python manage.py test system.tests_security --verbosity=2

# XML-RPC-kontrakttestene over HTTP (eksterne integrationer mockes):
docker exec bpc_admin_site_django python manage.py test system.tests_rpc_contract --verbosity=2

# Administrations-API'ets seks endpoints og deres HTTP-svar:
docker exec bpc_admin_site_django python manage.py test system.tests_api --verbosity=2

# Client-key-testene, som kalder Python-funktionerne direkte:
docker exec bpc_admin_site_django python manage.py test system.tests_client_key_auth --verbosity=2

# Google Cloud Storage-backendens integration med Google-klienten (uden netværk):
docker exec bpc_admin_site_django python manage.py test system.tests.GoogleCloudStorageTests --verbosity=2

# Storage-konfiguration samt to-faktor-login og -opsætning:
docker exec bpc_admin_site_django python manage.py test \
  system.tests.StorageConfigurationTests account.tests.TwoFactorLoginTests \
  account.tests.TwoFactorSetupTests --verbosity=2

# Én testklasse eller -metode:
docker exec bpc_admin_site_django python manage.py test \
  system.tests_security.APIKeyDeleteScopingTests

# Alle opdagede tests:
docker exec bpc_admin_site_django python manage.py test
```

XML-RPC-kontrakttestene bruger Django's testklient til HTTP-forespørgsler og den
rigtige XML-RPC-dispatcher, men ikke en kørende webserver. Cicero, Quria,
SMS-teknik, EasyAppointments og hændelsesnotifikationer mockes, så testene
kontakter ikke disse integrationer.

## Uden container

Kører du Django lokalt, så fra `admin_site/`-mappen med `DB_*`-miljøvariabler
sat mod en PostgreSQL, du har adgang til. Sæt også `SECRET_KEY`, `TIME_ZONE` og
`LANGUAGE_CODE`:

```bash
cd admin_site && python manage.py test system.tests_security
```

## Relaterede tjek

```bash
# Konfigurations-/import-tjek (fanger fx en fjernet import):
docker exec bpc_admin_site_django python manage.py check

# Manglende migrationer:
docker exec bpc_admin_site_django python manage.py makemigrations --check --dry-run
```

Den nuværende CI-workflow bygger Docker-imaget, men kører ikke disse tjek.

## Ved opgradering af Python eller Django

Kør hele testsuiten både før og efter opgraderingen. En vellykket testkørsel
viser, at migrationerne virker på en ny testdatabase, men ikke nødvendigvis på
eksisterende data. Test derfor også migrationerne på en isoleret kopi af en
eksisterende database, aldrig direkte på produktionsdatabasen som test. De
mockede integrationer kræver desuden separat afprøvning, hvis forbindelsen til
de eksterne tjenester skal verificeres.
