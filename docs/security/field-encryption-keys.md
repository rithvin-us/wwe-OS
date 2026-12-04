# Field encryption keys (`FIELD_ENCRYPTION_KEY`)

Sensitive HR columns (`salary`, `bank_account`, `ifsc_code`, `uan`,
`pf_number`, `esic_number`, `face_embedding`) are encrypted at rest with
`cryptography.fernet.MultiFernet` (`platform/shared/crypto.py`).

## Generating a key

Run on a trusted machine:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Set `FIELD_ENCRYPTION_KEY=<key>` on both the backend web service and the
scheduler worker in Render (and in `.env.prod` for self-hosted deployments).
Production refuses to read or write encrypted columns when
`FIELD_ENCRYPTION_KEY` is unset.

## Backup and restore drill

Losing `FIELD_ENCRYPTION_KEY` makes encrypted HR columns unreadable, even if
you have a valid database backup.

1. Store an offline copy of `FIELD_ENCRYPTION_KEY` in the operator's password
   manager / encrypted USB vault **separate from** the database dump.
2. When taking a database snapshot, verify that the stored offline key matches
   the active Render secret.
3. Quarterly restore drill: restore the latest database dump into a temporary
   staging database, set `FIELD_ENCRYPTION_KEY` from the offline backup, and
   run `cd platform && python manage.py shell -c "from hr.backend.models import Employee; print(Employee.objects.count(), Employee.objects.first().salary)"`
   to confirm decryption succeeds.

## Key rotation (zero downtime)

`FIELD_ENCRYPTION_KEY` accepts a comma-separated list of keys. The **first**
key encrypts all new writes; every listed key is accepted for decryption.

1. Generate a new key `NEW_KEY`.
2. Set `FIELD_ENCRYPTION_KEY=NEW_KEY,OLD_KEY` and redeploy.
3. Re-save existing rows (or run `rotate_token` in a one-off script) so all
   rows are encrypted under `NEW_KEY`.
4. Remove `OLD_KEY` from `FIELD_ENCRYPTION_KEY` once no rows remain encrypted
   with it.
