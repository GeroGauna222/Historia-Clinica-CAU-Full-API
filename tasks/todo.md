# Group appointment management checklist

## 1. Establish the membership permission

- [x] Add the flag to `db/init.sql` and an ordered migration under `db/migrations/`.
- [x] Change the membership replacement in `grupos_routes.py` to preserve retained rows when saving the submitted roster. Keep duplicate member additions idempotent.
- [x] Verify fresh bootstrap and migration of an existing database. Cover default false, permission preservation on group edits, and removal followed by re-addition in the MySQL integration run.
- [x] In `usuarios_routes.py`, clear all appointment-management grants in the transaction that deactivates the account. Keep the group memberships.
- [x] Cover deactivation and reactivation in `test_usuarios_routes.py`. Verify that membership rows are preserved and the grant stays cleared after reactivation.

## 2. Let directors administer permissions

Depends on task 1.

- [x] Add the membership PATCH and read the current grant in the director's members dialog. Check account eligibility inside the grant transaction. Put the request in a frontend service using the existing session-aware Axios client.
- [x] Verify that a director can enable and revoke independently for the same professional in two groups. Verify a reactivated account regains group access after a new director grant. Cover repeated requests, invalid booleans, missing membership, ineligible users, unauthenticated access, and denial for `profesional`, `administrativo`, and `area`.
- [x] Verify that other users have no grant control and that failed saves preserve the displayed value.

## 3. Enforce the grant for appointment creation

Depends on task 2.

- [x] Authorize professional creation by membership in `turnos_routes.py` and return the viewer's effective capability in the group reads in `grupos_routes.py`.
- [x] Cover successful single creation, regular batches (including `en_tanda`), and an annual batch with multiple lines in the same authorized rehabilitation group. Verify `creado_por`, existing overlap checks, and rollback if a batch insert fails.
- [x] Assert 403 and zero inserts for missing grants, revoked grants, removed members, and a professional's annual batch with multiple groups. Include a request where the professional has grants in both groups.
- [x] Run regression coverage for operator creation modes. In MySQL, verify that a revoke committed before the booking acquires the membership lock prevents the entire request from creating appointments.

## 4. Enforce the grant for edits, cancellations, and attendance

Depends on task 3.

- [x] Use the appointment's stored group to authorize edit, cancellation preview, and cancellation. Enforce the same group and patient on delegated edits, and check permission again when the user confirms a cancellation.
- [x] Verify that a professional can edit and cancel an appointment created by someone else in an authorized group. Deny management in other groups, after revocation, and for a group-changing edit, including when the destination is also authorized.
- [x] Verify attendance updates are authorized by the stored group in both attendance paths. Cover denial outside the group and after revocation. Verify individual attendance and group calling through their existing rules.
- [x] Verify rehabilitation cancellation preserves earlier appointments and only removes the applicable appointments for the same patient and group. Cover appointment capabilities in the group listings and patient history.

## 5. Enable the calendars for authorized professionals

Depends on task 4.

- [x] Use the group capability at every creation entry point in `CalendarioGrupo.vue` and `AgendaBloquesGrupales.vue`. Offer regular batches on fixed-group calendars and bind every line of a professional's annual batch in Rehabilitación to the single authorized group selected for creation.
- [x] Use the returned appointment capability for edit, cancellation, and attendance controls on group appointments. Check the calendars, patient history, personal agenda, and dashboard. Reuse the existing rehabilitation confirmation before deleting from history. Extend Vue coverage for those actions. Verify entitled and non-entitled groups, an empty permitted-group list, dedicated FKT/RPG batch creation, an annual preview and submission with one shared group, a save denied after revocation, and the existing operator controls for multi-group annual batches.
- [x] Run backend `python -m pytest`, frontend `npm run test`, ESLint without auto-fix, and `npm run build`. Check API health through the isolated Flask test client. With test sessions, grant access in one of two groups, create appointments and a batch there, edit, record attendance for, and cancel an appointment another user created, verify denial in the other group, then revoke and retry. Exercise a standard group, Rehabilitación, FKT, and RPG.

## Verification evidence

- Backend pytest: 412 passed.
- Frontend Vitest: 373 passed across 33 files. The production build and read-only ESLint both exited successfully.
- The review follow-up verifies the effective permission in group detail, creating from the standard group calendar, refresh after a rejected attendance update, and allowed and denied group writes.
- Isolated MySQL 8.0.41: fresh installation, migration with existing memberships, member grant lifecycle, authorized and denied appointment writes, group isolation, FKT and RPG batches, and dashboard capabilities.
- Concurrency: a booking blocked on the membership lock was denied after revocation committed. Rehabilitation cancellation preserved an appointment concurrently moved to another group.
